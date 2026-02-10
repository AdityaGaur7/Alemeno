import os

import pandas as pd
from celery import shared_task
from django.conf import settings
from django.db import transaction

from .models import Customer, Loan


@shared_task
def ingest_initial_data():
    """
    Background task to ingest both customer and loan Excel sheets.
    Safe to run multiple times thanks to update_or_create.
    """
    base_dir = settings.BASE_DIR
    customer_path = os.path.join(base_dir, "customer_data.xlsx")
    loan_path = os.path.join(base_dir, "loan_data.xlsx")

    if os.path.exists(customer_path):
        ingest_customers(customer_path)
    if os.path.exists(loan_path):
        ingest_loans(loan_path)


def ingest_customers(path: str):
    df = pd.read_excel(path)

    with transaction.atomic():
        for _, row in df.iterrows():
            customer_id = int(row["customer_id"])
            monthly_salary = int(row["monthly_salary"])
            approved_limit = int(row["approved_limit"])
            current_debt = float(row.get("current_debt", 0))

            Customer.objects.update_or_create(
                id=customer_id,
                defaults={
                    "first_name": row["first_name"],
                    "last_name": row["last_name"],
                    "phone_number": str(row["phone_number"]),
                    "monthly_income": monthly_salary,
                    "approved_limit": approved_limit,
                    "current_debt": current_debt,
                },
            )


def ingest_loans(path: str):
    df = pd.read_excel(path)

    with transaction.atomic():
        for _, row in df.iterrows():
            loan_id = int(row["loan id"])
            customer_id = int(row["customer id"])

            customer = Customer.objects.get(id=customer_id)

            loan_amount = float(row["loan amount"])
            tenure = int(row["tenure"])
            interest_rate = float(row["interest rate"])
            monthly_installment = float(row["monthly repayment (emi)"])

            Loan.objects.update_or_create(
                id=loan_id,
                defaults={
                    "customer": customer,
                    "loan_amount": loan_amount,
                    "tenure": tenure,
                    "interest_rate": interest_rate,
                    "monthly_installment": monthly_installment,
                    "emis_paid_on_time": int(row["EMIs paid on time"]),
                    "start_date": row["start date"],
                    "end_date": row["end date"],
                    "is_active": True,
                },
            )

