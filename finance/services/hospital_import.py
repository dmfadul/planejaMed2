# finance/services/hospital_import.py

from django.db import transaction
from django.db.models import Max

from finance.models import (
    HospitalFinancialBatch,
    HospitalFinancialEntry,
    FinanceEntry,
    FinanceSource,
)

from core.models import User
from finance.models.finance_entry import FinanceCategory

from .huem_financial import build_hospital_financial_map


# TODO: add a check for new values in procedure_description
@transaction.atomic
def create_original_batch(*, month, document, rows, created_by):
    latest_version = (
        HospitalFinancialBatch.objects
        .filter(
            month=month,
            batch_type=HospitalFinancialBatch.BatchType.ORIGINAL,
        )
        .aggregate(value=Max("version"))["value"]
        or 0
    )

    batch = HospitalFinancialBatch.objects.create(
        month=month,
        batch_type=HospitalFinancialBatch.BatchType.ORIGINAL,
        version=latest_version + 1,
        uploaded_document=document,
        created_by=created_by,
    )

    entries = [
        HospitalFinancialEntry(
            batch=batch,
            row_number=index,
            health_plan_name=row["Nome Convênio"],
            procedure_description=row["Descrição Procedimento"],
            provider_name=row["Nome Prestador"],
            doctor=row.get("doctor"),
            transfer_description=row["Descrição Repasse"],
            amount=row["Valor"],
        )
        for index, row in enumerate(rows, start=2)
    ]

    HospitalFinancialEntry.objects.bulk_create(entries)

    huem_financial_map = build_hospital_financial_map(month, HospitalFinancialBatch.BatchType.ORIGINAL)
    for key, amount in huem_financial_map.items():
        user = User.objects.filter(id=key[0]).first()
        category, _ = FinanceCategory.objects.get_or_create(
            name="RP. HUEM",
            code="passedover_by_huem",
        )
        description = key[1]
        entry_type = FinanceEntry.EntryType.CREDIT
        source  = FinanceSource.objects.filter(name="huem").first()

        FinanceEntry.objects.update_or_create(
            month=month,
            user=user,
            category=category,
            description=description,
            entry_type=entry_type,
            source=source,
            defaults={
                "amount": amount,
            },
        )

    return batch