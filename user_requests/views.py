import logging
from datetime import date
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from shifts.models import Center, Month, Shift

logger = logging.getLogger(__name__)

WEEKDAYS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
MONTHS_SHORT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _calendar_weeks(month, center, user):
    """Month calendar table with per-day flags for styling."""
    dates = {}
    for d in month.days:
        d = d.date() if hasattr(d, "date") else d
        dates[d.day] = d
    holidays = set(month.holidays.values_list("day", flat=True))
    my_days = set(
        Shift.objects.filter(user=user, month=month, center=center).values_list("day", flat=True)
    )
    today = date.today()
    first_date = min(dates.values())

    weeks = []
    for week in month.gen_calendar_table():
        row = []
        for col, day in enumerate(week):
            if day == "":
                row.append(None)
                continue
            d = dates.get(day)
            row.append({
                "day": day,
                "is_weekend": col >= 5,
                "is_holiday": day in holidays,
                "is_today": d == today,
                "is_past": d is not None and d < today,
                "is_first": d is not None and (d.day == 1 or d == first_date),
                "month_short": MONTHS_SHORT[d.month - 1] if d else "",
                "has_mine": day in my_days,
            })
        weeks.append(row)
    return weeks


@login_required
def schedule(request):
    user = request.user
    month = Month.objects.current()
    if not month:
        logger.error("No current month found.")
        return render(request, "user_requests/error.html", {"message": "No current month available."})

    shifts = list(Shift.objects.filter(user=user, month=month).select_related("center"))
    shifts.sort(key=lambda s: (s.center.abbreviation, s.date, s.start_time))

    today = date.today()
    groups = []
    total_hours = 0
    for s in shifts:
        shift_date = s.date
        if hasattr(shift_date, "date"):
            shift_date = shift_date.date()
        hours = (s.end_time - s.start_time) % 24 or 24
        total_hours += hours
        entry = {
            "shift_id": s.id,
            "center": s.center.abbreviation,
            "day": shift_date.day,
            "weekday": WEEKDAYS[shift_date.weekday()],
            "month_short": MONTHS_SHORT[shift_date.month - 1],
            "start": f"{s.start_time:02d}:00",
            "end": f"{s.end_time:02d}:00",
            "start_hour": s.start_time,
            "end_hour": s.end_time,
            "hours": hours,
            "is_weekend": shift_date.weekday() >= 5,
            "is_past": shift_date < today,
            "is_today": shift_date == today,
        }
        if not groups or groups[-1]["center"] != entry["center"]:
            groups.append({"center": entry["center"], "entries": []})
        groups[-1]["entries"].append(entry)

    context = {
        "groups": groups,
        "shift_count": len(shifts),
        "total_hours": total_hours,
        "month_name": month.name,
        "year": month.year,
    }
    return render(request, "user_requests/schedule.html", context=context)

@login_required
def calendar(request, center_abbr):
    center = get_object_or_404(Center, abbreviation=center_abbr)
    month = Month.objects.current()
    if not month:
        logger.error("No current month found.")
        return render(request, "user_requests/error.html", {"message": "No current month available."})

    calendar_data  = {
        "current_user_crm": request.user.crm,
        "open_center": center,
        "month_number": month.number,
        "month_name": month.name,
        "year": month.year,
        "weeks": _calendar_weeks(month, center, request.user),
        "centers_list": Center.objects.all(),
    }
    
    return render(request, "user_requests/calendar.html", context=calendar_data)


@login_required
def notifications(request):
    return render(request, "user_requests/notifications.html", context={})