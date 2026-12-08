from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.http import JsonResponse, HttpResponseForbidden, HttpResponseBadRequest, Http404
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages

from core.models import User
from shifts.models import Month
from finance.grids import FINANCE_GRIDS, CONSTANTS_GRIDS
from finance.forms import UploadedDocumentForm

from finance.models import (
    FinanceConstant,
    FinanceEntry,
    FinanceCategory,
    FinanceSource
)

from .grids_builder import (
    build_income_grid,
    build_constant_grid,
    build_user_monthly_hours_payload,
)

from .services import (
    process_uploaded_document,
    create_original_batch
)


@login_required
def user_finance_monthly_data(request, month_id=None):
    user = request.user

    today = datetime.now().date()
    current_month = Month.get_current()
    last_month = current_month.get_previous()

    if month_id:
        month = get_object_or_404(Month, id=month_id)
    elif today <= current_month.break_date.date():
        month = last_month
    else:
        month = current_month

    data = build_user_monthly_hours_payload(user, month)
    return JsonResponse(data)

@login_required
def finance_spreadsheet(request):  
    month_year = request.GET.get("month_year")
    if month_year:
        selected_month_number, selected_year = month_year.split("-")
        
        month = get_object_or_404(
        Month,
        number=selected_month_number,
        year=selected_year,
        )
    else:
        month = Month.get_current()

    selected_grid_key = request.GET.get("grid", "input")
    selected_grid = FINANCE_GRIDS.get(selected_grid_key)

    if selected_grid is None:
        selected_grid_key = "input"
        selected_grid = FINANCE_GRIDS["input"]

    grid = build_income_grid(
        month=month,
        columns=selected_grid["columns"],
    )

    months = Month.objects.all().order_by("-year", "-number")

    return render(request, "finance/spreadsheet.html", {
        "month": month,
        "months": months,
        "grid": grid,
        "grids": FINANCE_GRIDS,
        "selected_grid_key": selected_grid_key,
    })


@login_required
def edit_cell(request, grid_key, month_id, user_id, column_key):
    month = get_object_or_404(Month, id=month_id)
    user = get_object_or_404(User, id=user_id)
    column = get_column_or_404(grid_key, column_key)

    if not column.get("editable", False):
        return HttpResponseForbidden("Protected cell")
    
    category = FinanceCategory.objects.filter(code=column["category_code"]).first()

    source = FinanceSource.objects.filter(name=column["source"]).first()   
    if source is None:
        return HttpResponseBadRequest("Invalid source")

    entry = FinanceEntry.objects.filter(
        month=month,
        user=user,
        category=category,
        description=f"{column['key']}",
        entry_type=column["entry_type"],
        source=source,
    ).first()

    value = entry.amount if entry else Decimal("0.00")

    return render(request, "finance/partials/cell_input.html", {
        "month": month,
        "user": user,
        "column": column,
        "value": value,
        "selected_grid_key": grid_key,
    })


@login_required
@require_POST
def update_cell(request, grid_key, month_id, user_id, column_key):
    month = get_object_or_404(Month, id=month_id)
    user = get_object_or_404(User, id=user_id)
    column = get_column_or_404(grid_key, column_key)

    if not column.get("editable"):
        return HttpResponseForbidden("Protected cell")

    raw_value = parse_amount_input(request.POST.get("value", ""))

    try:
        amount = Decimal(raw_value)
    except InvalidOperation:
        return HttpResponseBadRequest("Invalid number")
    
    category, _ = FinanceCategory.objects.get_or_create(
        name=column["category"], # 'category': 'R. ECO',
        code=column["category_code"], # 'category_code': 'realized_in_eco',
    )

    source = FinanceSource.objects.filter(name=column["source"]).first()   
    if source is None:
        return HttpResponseBadRequest("Invalid source")

    FinanceEntry.objects.update_or_create(
        month=month,
        user=user,
        category=category,
        description=f"{column['key']}",
        entry_type=column["entry_type"],
        source=source,
        defaults={
            "amount": amount,
        },
    )

    return render(request, "finance/partials/cell_display.html", {
        "month": month,
        "user": user,
        "column": column,
        "value": amount,
        "editable": True,
        "selected_grid_key": grid_key,
    })


@login_required
def finance_constants(request):
    month = Month.get_current()

    selected_grid_key = "constants"
    selected_grid = CONSTANTS_GRIDS.get(selected_grid_key)

    grid = build_constant_grid(
        rows=selected_grid["rows"],
        month=month,
    )

    return render(request, "finance/constants.html", {
        "month": month,
        "months": [],
        "grid": grid,
        "grids": [],
        "selected_grid_key": selected_grid_key,
    })


@login_required
def edit_constant_cell(request, month_id, row_key):
    month = get_object_or_404(Month, id=month_id)
    row = get_row_or_404("constants", row_key)

    constant = FinanceConstant.objects.filter(
        month=month,
        code=row["code"],
    ).first()

    value = constant.value if constant else Decimal("0.00")

    return render(request, "finance/partials/constant_cell_input.html", {
        "month": month,
        "user": request.user,
        "row": row,
        "value": value,
    })


@login_required
@require_POST
def update_constant_cell(request, month_id, row_key):
    month = get_object_or_404(Month, id=month_id)
    row = get_row_or_404("constants", row_key)

    if not row.get("editable"):
        return HttpResponseForbidden("Protected cell")

    raw_value = parse_amount_input(request.POST.get("value", ""))
    try:
        value = Decimal(raw_value)
    except InvalidOperation:
        return HttpResponseBadRequest("Invalid number")
    
    FinanceConstant.objects.update_or_create(
        month=month,
        code=row["code"],
        defaults={
            "value": value,
        },
    )

    return render(request, "finance/partials/constant_cell_display.html", {
        "month": month,
        "row": row,
        "value": value,
        "editable": True,
    })


def parse_amount_input(raw):
    """Accept "1234,56", "1.234,56" or "1234.56"; blank means zero."""
    raw = raw.strip().replace(" ", "")
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    return raw or "0"


def get_column_or_404(grid_key, column_key):
    grid_config = FINANCE_GRIDS.get(grid_key)
    
    if grid_config is None:
        raise Http404("Grid not found")

    for column in grid_config["columns"]:
        if column["key"] == column_key:
            return column

    raise Http404("Column not found")


def get_row_or_404(grid_key, row_key):
    grid_config = CONSTANTS_GRIDS.get(grid_key)
    
    if grid_config is None:
        raise Http404("Grid not found")

    for row in grid_config["rows"]:
        if row["key"] == row_key:
            return row

    raise Http404("Row not found")


@login_required
def upload_document_view(request):
    # first step is to create the respective entries in the database, 
    # when first uploaded. Get the function from the creation of non editable cells
    # and use it here to create the initial entries
    if not (request.user.is_superuser or request.user.is_staff):
        messages.error(request, "You do not have permission to upload documents.")
        return redirect("shifts:month_table")
    if request.method != "POST":
        return redirect("shifts:month_table")

    form = UploadedDocumentForm(request.POST, request.FILES)

    if form.is_valid():
        document = form.save(commit=False)
        # The month the document refers to comes from the modal's selector
        document.file_type = "detailed"
        document.save()
        # try:
        rows = process_uploaded_document(document)
        create_original_batch(
            month=document.month,
            document=document,
            rows=rows,
            created_by=request.user
        )
        # except Exception as e:
        #     messages.error(request, "The file could not be processed.")
        #     return redirect("finance:spreadsheet")
        
        messages.success(
            request,
            f"Documento enviado para {document.month.name}/{document.month.year}.",
        )
        return redirect(
            f"{reverse('finance:spreadsheet')}"
            f"?month_year={document.month.number}-{document.month.year}"
        )
    else:
        error_text = " | ".join(
            [f"{field}: {', '.join(errors)}" for field, errors in form.errors.items()]
        )
        messages.error(request, error_text)

    return redirect("finance:spreadsheet")