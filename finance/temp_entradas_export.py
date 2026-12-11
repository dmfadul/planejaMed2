"""
TEMP-ENTRADAS-EXPORT: downloads the finance "Entradas" grid as an .xlsx with the
same layout as the ENTRADAS tab of the "CONTAS ANESTESIO" workbook.

To remove: delete this file and everything marked TEMP-ENTRADAS-EXPORT in
finance/urls.py and finance/templates/finance/spreadsheet.html.
"""
from decimal import Decimal
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import column_index_from_string, get_column_letter

from finance.grids import INPUT_GRID_COLUMNS
from finance.grids_builder import build_income_grid
from shifts.models import Month

# App column key -> ENTRADAS column letter
COLUMN_MAP = {
    "user_name": "C",
    "crm": "D",
    "individual_particular_consult": "H",
    "individual_convenios_consult": "I",
    "individual_sus_ambulatoryconsult": "J",
    "individual_sus_aihconsult": "K",
    "eco_particular_direct": "L",
    "eco_unimed_coops": "M",
    "eco_copan_coops": "N",
    "huem_particular_direct": "O",
    "huem_unimed_coops": "P",
    "huem_coopan_coops": "Q",
    "rp_huem_particular_proc": "R",
    "rp_huem_convenios_proc": "S",
    "rp_huem_ambulatory_proc": "T",
    "rp_huem_aih_proc": "U",
}

# The tab's header (rows 3-5). Columns the app has no data for keep their header,
# so every column stays at its original letter, but are left empty.
# (first column, last column, color, row 3 title, row 4 titles, row 5 titles)
HEADER_GROUPS = [
    ("E", "E", "EDEAFF", "ADM", ["Horas"], ["Adicionais"]),
    ("F", "G", "EDEAFF", "FÉRIAS E AUXILIOS", ["Horas"] * 2, ["Rot", "Urg"]),
    ("H", "K", "E2EFDA", "INDIVIDUAL",
     ["Particular", "Convênios", "SUS Amb", "SUS AIH"], ["Cons"] * 4),
    ("L", "N", "92D050", "REALIZADAS NO ECO",
     ["Partic", "Unimed", "Copan"], ["Direto", "Cooperados", "Cooperados"]),
    ("O", "Q", "F8CBAD", "REALIZADAS NO HUEM",
     ["Partic", "Unimed", "Copan"], ["Direto", "Cooperados", "Cooperados"]),
    ("R", "V", "F8CBAD", "REPASSADAS PELO HUEM",
     ["Partic", "Convênios", "Ambu", "AIH", "SOMA"], ["Proc"] * 4 + ["Relat Huem"]),
    ("W", "AD", "F8CBAD", "EM HORAS HUEM",
     ["ROT", "URG"] * 4, ["CCG", "CCG", "CCO", "CCO", "CCQ", "CCQ", "SADT", "SADT"]),
    ("AE", "AF", "F8CBAD", "EM HORAS ECO", ["ROT", "URG"], ["ECO", "ECO"]),
    ("AG", "AG", "DDEBF7", "AJUSTES", ["EM MOEDA"], ["PRODUÇÃO"]),
    ("AH", "AK", "DDEBF7", "AJUSTES", ["EM MOEDA"] * 4, ["CCG", "CCO", "CCQ", "SADT"]),
    ("AL", "AL", "DDEBF7", "AJUSTES", ["ROT + URG"], ["ECO"]),
    ("AM", "AM", "DDEBF7", "ANO", ["INÍCIO"], ["GAC"]),
    ("AN", "AN", "DDEBF7", "", ["ADICIONAL"], ["48 H + 30%"]),
]

TOTALS_ROW = 6
FIRST_ROW = 7
LAST_ROW = 75  # last row summed by the original tab's totals
LAST_COLUMN = column_index_from_string("AN")
MONEY_FORMAT = "#,##0.00"

THIN = Side(style="thin")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center")


def _fill(color):
    return PatternFill("solid", fgColor=color)


def _write_header(ws, last_row):
    ws["C2"] = "COOPERHEC"
    ws["C2"].font = Font(name="Calibri", size=9, bold=True)
    ws["C2"].alignment = CENTER
    ws["C5"] = "ANESTESIOLOGISTA"
    ws["D5"] = "CRM"
    ws.cell(TOTALS_ROW, 3, "T O T A I S")

    for first, last, color, title, row_4, row_5 in HEADER_GROUPS:
        start = column_index_from_string(first)
        ws[f"{first}3"] = title
        for offset, (label_4, label_5) in enumerate(zip(row_4, row_5)):
            ws.cell(4, start + offset, label_4)
            ws.cell(5, start + offset, label_5)
            letter = get_column_letter(start + offset)
            if letter != "AM":  # start date, not summable
                ws[f"{letter}{TOTALS_ROW}"] = f"=SUM({letter}{FIRST_ROW}:{letter}{last_row})"
            for row in (3, 4, 5):
                ws.cell(row, start + offset).fill = _fill(color)
        if first != last:
            ws.merge_cells(f"{first}3:{last}3")

    for row in range(3, TOTALS_ROW + 1):
        for column in range(3 if row >= 5 else 5, LAST_COLUMN + 1):
            cell = ws.cell(row, column)
            cell.font = Font(name="Calibri", size=9)
            cell.alignment = CENTER
            cell.border = BORDER
            if row == TOTALS_ROW:
                cell.font = Font(name="Calibri", size=9, bold=True, color="FFFFFF")
                cell.fill = _fill("FF0000")
                cell.number_format = MONEY_FORMAT


def _write_doctor(ws, row_number, position, row):
    ws.cell(row_number, 2, position)

    for cell in row["cells"]:
        # A new app column must be mapped here explicitly: KeyError beats silently
        # leaving its money out of the sheet.
        letter = COLUMN_MAP[cell["column"]["key"]]
        value = cell["value"]
        if letter == "D" and str(value).isdigit():
            value = int(value)
        elif letter not in "CD":
            # get_cell_value returns an HttpResponse if the column's source is missing
            if not isinstance(value, Decimal):
                raise ValueError(f"Invalid value for {cell['column']['key']}: {value!r}")
            value = value or None  # zeroes are blank, as in the app
        ws[f"{letter}{row_number}"] = value

    ws[f"V{row_number}"] = "=" + "+".join(f"{c}{row_number}" for c in "HIJKRSTU")

    for column in range(2, LAST_COLUMN + 1):
        cell = ws.cell(row_number, column)
        cell.font = Font(name="Calibri", size=11)
        cell.border = BORDER
        if column > 4:
            cell.number_format = MONEY_FORMAT
    ws[f"V{row_number}"].fill = _fill("D9D9D9")


def build_entradas_workbook(month):
    rows = build_income_grid(month=month, columns=INPUT_GRID_COLUMNS)["rows"]

    wb = Workbook()
    ws = wb.active
    ws.title = "ENTRADAS"

    _write_header(ws, last_row=max(LAST_ROW, FIRST_ROW + len(rows) - 1))
    for index, row in enumerate(rows):
        _write_doctor(ws, FIRST_ROW + index, index + 1, row)

    for column in range(5, LAST_COLUMN + 1):
        ws.column_dimensions[get_column_letter(column)].width = 12
    for letter, width in {"A": 2, "B": 4, "C": 38, "D": 9}.items():
        ws.column_dimensions[letter].width = width
    ws.freeze_panes = f"E{FIRST_ROW}"

    return wb


@login_required
@require_GET
def export_entradas_view(request, month_id):
    if not (request.user.is_staff or request.user.is_superuser):
        return HttpResponseForbidden("Staff only")

    month = get_object_or_404(Month, id=month_id)
    output = BytesIO()
    build_entradas_workbook(month).save(output)

    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="ENTRADAS_{month.year}-{month.number:02d}.xlsx"'
    )
    return response
