import json
import logging
from io import BytesIO
from datetime import date

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
# from weasyprint import HTML


from django.db import transaction
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.template.loader import render_to_string

from core.models import User
from shifts.models import Center, Month
from shifts.services.table_services import (
    process_table_payload,
    build_table_data,
    build_alt_table_data,
    gen_month_table_printable
)

logger = logging.getLogger(__name__) 


@login_required
def month_table(request, center_abbr, month_num, year):
    center = get_object_or_404(Center, abbreviation=center_abbr)
    month = get_object_or_404(Month, number=month_num, year=year)

    table_data = build_table_data(
        center=center,
        table_type="MONTH",
        template="month_table",
        month=month
    )

    table_data["status"] = "ORIGINAL" if month.is_locked else "REALIZADO"
    table_data["holidays"] = [h.day for h in month.holidays.all()]

    context = {
        "table_data": table_data,
        "available_months": Month.objects.order_by("-year", "-number"),
    }
    return render(request, "shifts/table.html", context)


@login_required
def basetable(request, center_abbr):
    center = get_object_or_404(Center, abbreviation=center_abbr)

    table_data = build_table_data(
        center=center,
        table_type="BASE",
        template="basetable"
    )
    
    context = {"table_data": table_data}
    return render(request, "shifts/table.html", context)


@login_required
def doctor_basetable(request, center_abbr, crm):    
    doctor = get_object_or_404(User, crm=crm)
    center = get_object_or_404(Center, abbreviation=center_abbr)
    
    table_data = build_table_data(
        center=center,
        table_type="BASE",
        template="doctor_basetable",
        doctor=doctor
    )
    
    context = {"table_data": table_data}

    return render(request, "shifts/table.html", context)


def _is_admin(user):
    return user.is_authenticated and (user.is_superuser or user.is_staff)


def _doctor_choices(current):
    """Doctors for the control-panel picker (same set as /api/users/), always including `current`."""
    doctors = list(User.objects.filter(is_active=True, is_invisible=False).order_by("name"))
    if current not in doctors:
        doctors.append(current)
        doctors.sort(key=lambda d: d.name or "")
    return doctors


@user_passes_test(_is_admin)
def doctortable_base(request, crm):
    doctor = get_object_or_404(User, crm=crm)

    table_data = build_table_data(
        table_type="BASE",
        template="doctortable_base",
        doctor=doctor,
    )

    context = {"table_data": table_data, "doctors": _doctor_choices(doctor)}
    return render(request, "shifts/table.html", context)


@user_passes_test(_is_admin)
def doctortable_month(request, crm, month_num, year):
    doctor = get_object_or_404(User, crm=crm)
    month = get_object_or_404(Month, number=month_num, year=year)

    table_data = build_table_data(
        table_type="MONTH",
        template="doctortable_month",
        doctor=doctor,
        month=month,
    )

    table_data["status"] = "ORIGINAL" if month.is_locked else "REALIZADO"
    table_data["holidays"] = [h.day for h in month.holidays.all()]

    context = {
        "table_data": table_data,
        "available_months": Month.objects.order_by("-year", "-number"),
        "doctors": _doctor_choices(doctor),
    }
    return render(request, "shifts/table.html", context)


@login_required
def sum_doctors_base(request):
    table_data = build_table_data(
        table_type="HORAS-MÉDICO (BASE)",
        template="sum_doctors_base"
    )

    context = {"table_data": table_data}

    return render(request, "shifts/table.html", context)


@login_required
def sum_doctors_month(request, month_num, year):
    month = get_object_or_404(Month, number=month_num, year=year)

    table_data = build_table_data(
        table_type=f"HORAS-MÉDICO ({month.name.upper()}-{month.year})",
        template="sum_doctors_month",
        month=month
    )

    context = {"table_data": table_data}

    return render(request, "shifts/table.html", context)


@login_required
def sum_days_base(request, center_abbr):
    center = get_object_or_404(Center, abbreviation=center_abbr)
    
    table_data = build_table_data(
        center=center,
        table_type="HORAS-DIA (BASE)",
        template="sum_days_base"
    )
    
    context = {"table_data": table_data}

    return render(request, "shifts/table.html", context)


@login_required
def sum_days_month(request, center_abbr, month_num, year):
    center = get_object_or_404(Center, abbreviation=center_abbr)
    month = get_object_or_404(Month, number=month_num, year=year)

    table_data = build_table_data(
        center=center,
        month=month,
        table_type=f"HORAS-DIA ({month.name.upper()})",
        template="sum_days_month"
    )
    
    context = {"table_data": table_data}

    return render(request, "shifts/table.html", context)

@login_required
def shifts_balance(request):
    month = Month.objects.current()
    
    if request.user.is_superuser:
        filter_type = "removeZeroes"
        table_type = f"BALANÇO PLANTÕES"
    else:
        filter_type = "understaffed"
        table_type = f"HORAS DISPONÍVEIS"

    table_data = build_table_data(
        month=month,
        table_type=table_type,
        template="balance",
        filter_type=filter_type
    )

    context = {"table_data": table_data}
    return render(request, "shifts/table.html", context)
    

@user_passes_test(lambda u: u.is_superuser)
@require_POST
def update(request):
    try:
        updates = process_table_payload(request)
        return JsonResponse({"updates": updates})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@user_passes_test(lambda u: u.is_superuser)
@require_POST
def update_holiday(request):
    try:
        data = json.loads(request.body)
        month_number = data.get("monthNumber")
        year = data.get("year")
        holiday = data.get("day")

        if not holiday or not month_number or not year:
            return JsonResponse({"error": "Dados insuficientes."}, status=400)

        month = get_object_or_404(Month, number=month_number, year=year)
        month.toggle_holiday(int(holiday))

        return JsonResponse({"status": "success"})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@user_passes_test(lambda u: u.is_superuser)
@require_POST
def unlock_month(request):
    from vacations.models import ComplianceHistory

    keepers_id = request.POST.getlist("keep_entitlements[]", [])
    
    next_month = Month.objects.next()
    if not next_month:
        raise ValueError("Nenhum mês bloqueado encontrado.")
    
    with transaction.atomic():
        next_month.unlock()

        ComplianceHistory.populate_compliance_history(
            check_type="MONTH",
            keeper_ids=keepers_id
        )

        logger.info(f'{request.user.crm} unlocked month {next_month}')

        messages.success(request, "Mês desbloqueado com sucesso.")
        
    kwargs = {"center_abbr": "CCG",
              "month_num": next_month.number,
              "year": next_month.year}
    
    return redirect("shifts:month_table", **kwargs)


@user_passes_test(lambda u: u.is_superuser)
def report(request, month_num=None, year=None):
    exclude_eco = request.GET.get("exclude_eco") == "1"
    context = build_alt_table_data(month_num=month_num, year=year, exclude_eco=exclude_eco)
    return render(request, "shifts/alt_table.html", context)


# @user_passes_test(lambda u: u.is_superuser)
# def report_(request, month_num=None, year=None):
#     context = build_alt_table_data(
#         month_num=month_num,
#         year=year,
#     )

#     html_string = render_to_string(
#         "shifts/alt_table.html",
#         context=context,
#         request=request,
#     )

#     pdf_bytes = HTML(
#         string=html_string,
#         base_url=request.build_absolute_uri("/"),
#     ).write_pdf()

#     if month_num and year:
#         filename = f"escala_{month_num:02d}_{year}.pdf"
#     else:
#         filename = "escala_base.pdf"

#     response = HttpResponse(
#         pdf_bytes,
#         content_type="application/pdf",
#     )

#     response["Content-Disposition"] = (
#         f'attachment; filename="{filename}"'
#     )

#     return response

@user_passes_test(lambda u: u.is_superuser)
def print_table(request, center_abbr, month_num, year):
    center = get_object_or_404(Center, abbreviation=center_abbr)
    month_obj = get_object_or_404(Month, number=month_num, year=year)

    data_table = gen_month_table_printable(center,
                                           month_obj,
                                           include_crm=True,
                                           exclude_empty=center.abbreviation == "ECO")

      # Same "compress header day names to first letter" logic
    # In your Flask code you did: data_table[0][i] = data_table[0][i][0]
    for i in range(1, len(data_table[0])):
        cell = data_table[0][i]
        if isinstance(cell, str) and cell:
            data_table[0][i] = cell[0]

    first_header = ["HOSPITAL UNIVERSITÁRIO EVANGÉLICO MACKENZIE"] + [""] * (len(data_table[0]) - 1)
    if center.abbreviation == "ECO":
        first_header = ["ECO MEDICAL CENTER"] + [""] * (len(data_table[0]) - 1)


    second_header = ["Grupo de Anestesiologia de Curitiba"] + [""] * (len(data_table[0]) - 1)
    second_header[len(data_table[0]) // 3] = f"{center.name} - {center.abbreviation}"

    if len(data_table[0]) == 32:
        second_header_index = 21
    elif len(data_table[0]) == 29:
        second_header_index = 19
    else:
        second_header_index = 20
    second_header[second_header_index] = f"COMPETÊNCIA: {month_obj.name}/{month_obj.year}"

    third_header = [f"RESPONSÁVEL: {month_obj.leader}"] + [""] * (len(data_table[0]) - 1)
    third_header[len(data_table[0]) // 2] = f"CURITIBA, {date.today().day}/{month_obj.number}/{month_obj.year}"

    # IMPORTANT: you had repeatRows=4, so keep 4 header rows.
    # Your Flask code says repeatRows=4 but only prepended 2 headers + data_table (which already has 2 header rows)
    data = [first_header, second_header] + data_table

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        topMargin=10,
    )

    table = Table(data)

    style = TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),

        ("SPAN", (0, 0), (len(data[0]) - 1, 0)),

        ("SPAN", (0, 1), (len(data[0]) // 3 - 1, 1)),
        ("SPAN", (len(data[0]) // 3, 1), (2 * len(data[0]) // 3 - 1, 1)),
        ("SPAN", (2 * len(data[0]) // 3, 1), (-1, 1)),

        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("ALIGN", (0, 1), (-1, 1), "CENTER"),
        ("VALIGN", (0, 1), (-1, 1), "MIDDLE"),
    ])

    table.setStyle(style)
    table.repeatRows = 4  # same as Flask

    doc.build([table])
    buffer.seek(0)

    pdf_bytes = buffer.getvalue()
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = 'inline; filename="report.pdf"'

    return resp