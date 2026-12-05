import json
from core.models import User
from core.constants import MESES
from .table_utils import translate_to_table
from shifts.models import TemplateShift as TS
from shifts.models import Center, Month, Shift
from django.shortcuts import get_object_or_404


def process_table_payload(request):
    """Update table data based on the request."""

    state = json.loads(request.body)
    action = state.get("action")   
    table_type = state.get("tableType")
    resolve_cell = make_cell_resolver(state)
    
    if action == "add":
        updates = add_shift(state, table_type, resolve_cell)
    elif action == "remove":
        updates = remove_shift(state, table_type, resolve_cell)
    else:
        raise ValueError("Improper action or table type.")

    return updates


def make_cell_resolver(state):
    """Return a function mapping a cell id to (doctor, center, col_a, col_b).

    Center tables (one center, one row per doctor) use cell-<crm>-<a>-<b>.
    Doctor tables (one doctor, one row per center; state has "doctorCRM")
    use cell-<CENTER>-<a>-<b>.
    """
    doctor_crm = state.get("doctorCRM")

    if doctor_crm:
        doctor = get_object_or_404(User, crm=int(doctor_crm))
        centers = {}

        def resolve(cell_id):
            _, center_abbr, col_a, col_b = cell_id.split("-")
            if center_abbr not in centers:
                centers[center_abbr] = get_object_or_404(Center, abbreviation=center_abbr)
            return doctor, centers[center_abbr], col_a, col_b
    else:
        center = get_object_or_404(Center, abbreviation=state.get("center"))

        def resolve(cell_id):
            _, crm, col_a, col_b = cell_id.split("-")
            return User.objects.get(crm=int(crm)), center, col_a, col_b

    return resolve


def to_table_cell_id(cell_id, doctor, center, state):
    """translate_to_table keys by doctor crm; map back to the caller's cell id scheme."""
    if not state.get("doctorCRM"):
        return cell_id
    return cell_id.replace(f"cell-{center.abbreviation}-", f"cell-{doctor.crm}-", 1)


def remove_shift(state, table_type, resolve_cell):
    updates = []
    for cell in state.get("selectedCells"):
        cell_id = cell.get("cellID")
        doctor, center, weekday, week_index = resolve_cell(cell_id)

        if table_type == "BASE":
            shifts = TS.objects.filter(
                user=doctor,
                center=center,
                weekday=int(weekday),
                index=int(week_index),
            )

        elif table_type == "MONTH":
            day = int(week_index)
            year = state.get("year")

            month_name = state.get("month")
            number = MESES.index(month_name.capitalize()) + 1
            month = get_object_or_404(Month, number=int(number), year=int(year))

            shifts = Shift.objects.filter(
                user=doctor,
                center=center,
                month=month,
                day=day,
            )

        if not shifts:
            return []
        
        for shift in shifts:
            shift.delete()

        updates.append({
            "cellID": cell_id,
            "newValue": "",
        })

    return updates


def add_shift(state, table_type, resolve_cell):
    new_values = state.get("newValues")

    updates = []
    for cell_id, value in new_values.items():      
        doctor, center, weekday, idx = resolve_cell(cell_id)
        
        shift_code = value.get("shiftCode")
        if shift_code == "-":
            start_time = int(value.get("startTime", 0))
            end_time = int(value.get("endTime", 0))
        else:
            start_time, end_time = TS.convert_to_hours(shift_code)

        print("table_type", table_type)
        if table_type == "BASE":
            TS.add(doctor=doctor,
                   center=center,
                   week_day=int(weekday),
                   week_index=int(idx),
                   start_time=start_time,
                   end_time=end_time)

            new_shifts = TS.objects.filter(
                user=doctor,
                center=center,
                weekday=int(weekday),
                index=int(idx),
            ).all()


        elif table_type == "MONTH":
            day = int(idx)
            year = state.get("year")
            
            month_name = state.get("month")
            number = MESES.index(month_name.capitalize()) + 1
            month = get_object_or_404(Month, number=int(number), year=int(year))

            month = get_object_or_404(Month, number=int(number), year=int(year))
            Shift.add(doctor=doctor,
                      center=center,
                      month=month,
                      day=day,
                      start_time=start_time,
                      end_time=end_time)
            
            new_shifts = Shift.objects.filter(
                user=doctor,
                center=center,
                month=month,
                day=day,
            ).all()

        new_shifts = translate_to_table(new_shifts)
        
        updates.append({
            "cellID": cell_id,
            "newValue": new_shifts.get(to_table_cell_id(cell_id, doctor, center, state)),
        })

    return updates
