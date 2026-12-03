from decimal import Decimal

from django.http import HttpResponseBadRequest

from decimal import Decimal
from django.db.models.functions import Collate
from core.db.sqlite_collations import COLLATION_NAME

from core.models import User
from finance.models import (
    FinanceEntry,
    FinanceCategory,
    FinanceSource
)


def build_income_grid(month, columns):    
    users = User.objects.filter(is_active=True, is_invisible=False).order_by(Collate("name", COLLATION_NAME), "id")

    rows = []
    for user in users:
        row = {
            "user": user,
            "cells": [],
        }

        for column in columns:
            value = get_cell_value(
                user=user,
                column=column,
                month=month,
            )

            row["cells"].append({
                "column": column,
                "value": value,
                "editable": column.get("editable", False),
                "protected": not column.get("editable", False)
            })

        rows.append(row)
    
    return {
        "columns": columns,
        "rows": rows,
        "totals": build_totals_row(columns, rows),
    }


def build_totals_row(columns, rows):
    """Sum each numeric column across all rows; identifying columns stay blank."""
    totals = []
    for index, column in enumerate(columns):
        if column.get("kind") == "text" or column["key"] in ("user_name", "crm"):
            totals.append("Σ TOTAL" if index == 0 else "")
            continue

        values = [
            row["cells"][index]["value"]
            for row in rows
            if isinstance(row["cells"][index]["value"], (Decimal, int, float))
            and not isinstance(row["cells"][index]["value"], bool)
        ]
        totals.append(sum(values, Decimal("0.00")) if values else "")

    return totals


def get_cell_value(user, column, month):
    key = column["key"]
    is_editable = column.get("editable", False)

    if is_editable:
        category = FinanceCategory.objects.filter(
            name=column["category"],
            code=column["category_code"],
        ).first()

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

        if entry is None:
            return Decimal("0.00")

        return entry.amount

    if key == "user_name":
        return user.name
    
    if key == "crm":
        return getattr(user, "crm", "")
    