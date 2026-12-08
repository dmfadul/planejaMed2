from shifts.models import Center, Month


def global_context(request):
    """
    Adds global context variables to all templates.
    """
    # Get all centers from the database
    centers = Center.objects.all()
    next_locked_month = Month.objects.next()
    can_create_month = Month.objects.can_create()
    current_month = Month.get_current()

    # Months offered in the finance document upload modal (staff only)
    upload_months = []
    upload_default_month_id = None
    user = getattr(request, "user", None)
    if user is not None and (user.is_superuser or user.is_staff):
        upload_months = Month.objects.order_by("-year", "-number")
        previous_month = current_month.get_previous() if current_month else None
        upload_default_month_id = previous_month.id if previous_month else None

    # Return the context dictionary
    return {
        'nav_section': _nav_section(request),
        'centers': centers,
        'current_month_name': current_month.name,
        'next_locked_month': next_locked_month,
        'can_create_month': can_create_month,
        'upload_months': upload_months,
        'upload_default_month_id': upload_default_month_id,
    }




# url name (or namespace) -> navbar menu that gets the "active" highlight
_NAV_SECTIONS = {
    "month_table": "meses", "doctortable_month": "meses", "sum_days_month": "meses",
    "basetable": "bases", "doctor_basetable": "bases", "doctortable_base": "bases", "sum_days_base": "bases",
    "schedule": "calendario", "calendar": "calendario", "home": "calendario", "shifts_balance": "calendario",
    "vacations_dashboard": "beneficios",
    "notifications": "notificacoes",
    "profile_update": "perfil",
}


def _nav_section(request):
    match = getattr(request, "resolver_match", None)
    if match is None:
        return ""
    if match.namespace == "finance":
        return "financeiro"
    return _NAV_SECTIONS.get(match.url_name, "")
