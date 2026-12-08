import logging
from rest_framework import status
from django.db import transaction
from django.contrib import messages
from core.permissions import IsAdmin
from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view
from django.views.decorators.http import require_GET
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404, redirect
from vacations.services import gen_compliance_report
from shifts.models import ShiftType, ShiftSnapshot
from vacations.models import ComplianceHistory
    

logger = logging.getLogger(__name__)


from shifts.models import (
    Center,
    Month,
    Shift
)

from .serializers import (
    CenterSerializer,
    MonthSerializer,
    ShiftSerializer
)


class MonthAPIview(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, selector=None, *args, **kwargs):
        if selector == "current":
            # Return current month info
            current_month = Month.objects.current()
            serializer = MonthSerializer(current_month)
        else:
            try:
                month_id = int(selector)
            except (TypeError, ValueError):
                return Response(
                    {"detail": "Invalid month. Use 'current' or a number from 1 to 12."},
                    status=status.HTTP_400_BAD_REQUEST,
                )        
            
            month = Month.objects.filter(number=month_id)
            year = request.query_params.get("year")
            if year:
                month = month.filter(year=year)
            month = month.order_by("-year").first()
            if month is None:
                return Response({"detail": "Month not found."}, status=status.HTTP_404_NOT_FOUND)
            serializer = MonthSerializer(month)

        return Response(serializer.data, status=status.HTTP_200_OK)
    
    def post(self, request):
        """Create a new month."""
        if not request.user.is_superuser and not request.user.is_admin:
            return Response({"detail": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
        
        if not Month.objects.can_create():
            from core.constants import MAX_MONTHS_AHEAD
            messages.error(request, f"Limite de {MAX_MONTHS_AHEAD} meses à frente atingido.")
            return redirect(request.META.get("HTTP_REFERER") or "/")

        keepers_id = request.POST.getlist("keep_entitlements[]", [])
        
        # The new month follows the last existing one (current or locked).
        # Base snapshot and compliance are recorded on that predecessor.
        predecessor = Month.objects.furthest()
        next_number, next_year = predecessor.next_number_year()

        with transaction.atomic():
            new_month = Month.new_month(next_number, next_year)
            new_month.populate_month()
            new_month.fix_users()

            ComplianceHistory.populate_compliance_history(
                check_type="BASE",
                keeper_ids=keepers_id,
                month=predecessor,
            )

            ShiftSnapshot.take_snapshot(predecessor, ShiftType.BASE)  

        logger.info(f'{request.user.crm} created a new month')
        messages.success(request, "Mês criado com sucesso.")

        kwargs = {"center_abbr": "CCG",
                  "month_num": new_month.number,
                  "year": new_month.year}        

        return redirect("shifts:month_table", **kwargs)
    

class MonthImpactView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        mode = request.query_params.get('mode', 'create').lower()

        if mode == 'create':
            month = Month.objects.furthest()
            data = gen_compliance_report(month=month, report_type="BASE", exclude_noncompliant=True)
        elif mode == 'unlock':
            month = Month.objects.next()
            data = gen_compliance_report(month=month, report_type="MONTH", exclude_noncompliant=True)

        return Response(data, status=status.HTTP_200_OK)
    

class CenterAPIview(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        """Retrieve center(s)."""
        if pk is not None:
            # Fetch and return the specific center details
            center = get_object_or_404(Center, pk=pk)
            serializer = CenterSerializer(center)

            return Response(serializer.data, status=status.HTTP_200_OK)
        
        # Fetch and return the list of centers
        centers = Center.objects.all()
        serializer = CenterSerializer(centers, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)
    

    def post(self, request):
        """Create a new center."""
        if not request.user.is_superuser and not request.user.is_admin:
            return Response({"detail": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
        
        serializer = CenterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    def put(self, request, pk=None):
        """Update an existing center."""
        center = get_object_or_404(Center, pk=pk)
        serializer = CenterSerializer(center, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data, status=status.HTTP_200_OK)
    
    def delete(self, request, pk=None):
        """Delete a center."""
        if not request.user.is_superuser and not request.user.is_admin:
            return Response({"detail": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
        
        center = get_object_or_404(Center, pk=pk)
        center.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)
    


@require_GET
def day_schedule(request, center_abbr, year, month_number, day):
    center = get_object_or_404(Center, abbreviation=center_abbr)
    month = get_object_or_404(Month, number=month_number, year=year)

    day_shifts = Shift.objects.filter(
        center=center,
        month=month,
        day=day
    )
    
    schedule_dict = {}
    for shift in day_shifts:
        if shift.user.crm not in schedule_dict:
            schedule_dict[shift.user.crm] = {
                "user": shift.user,
                "shifts": []
            }
        schedule_dict[shift.user.crm]["shifts"].append((shift.start_time, shift.end_time))

    for _, data in schedule_dict.items():
        # custom order: 07..23, 00..06  -> use modular key (h - 7) % 24
        sorted_shifts = sorted(
            data["shifts"],
            key=lambda t: ((t[0] - 7) % 24, t[1])  # tie-breaker by end time
        )
        # format "HH:00 - HH:00"
        data["shifts"] = [f"{s:02d}:00 - {e:02d}:00" for s, e in sorted_shifts]
        
    # Convert the schedule dictionary to a list of dictionaries
    schedule_data = []
    for values in schedule_dict.values():
        user_name = values["user"].name
        shifts_str = "<br>".join(values["shifts"])
        card_line = user_name + "<br>" + shifts_str
        schedule_data.append({
            "name": user_name,
            "crm": values["user"].crm,
            "cardLine": card_line,
            "shifts": values["shifts"],
        })

    schedule_data = sorted(schedule_data, key=lambda x: x["name"].lower())
        
    return JsonResponse({
        "status": "ok",
        "schedule": schedule_data,
    })


@api_view(["GET"])
def get_hours(request):
    month = Month.objects.current()

    crm = request.GET.get("crm") if request.GET.get("crm") else request.user.crm
    year = month.year
    month_number = month.number

    filter_kwargs = {
        "user__crm": crm,
        "month__year": year,
        "month__number": month_number
    }

    center_abbr = request.GET.get("center")
    if center_abbr:
        filter_kwargs["center__abbreviation"] = center_abbr
    
    day = request.GET.get("day", 0)
    if day and day.isdigit():
        filter_kwargs["day"] = int(day)

    shifts = Shift.objects.filter(**filter_kwargs).all()
    serializer = ShiftSerializer(shifts, many=True)

    return Response(serializer.data)