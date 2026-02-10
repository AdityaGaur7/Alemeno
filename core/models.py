from django.db import models


class Customer(models.Model):
    # Using explicit integer primary key so it can match provided Excel IDs.
    id = models.IntegerField(primary_key=True)  # customer_id
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    age = models.PositiveIntegerField(null=True, blank=True)
    phone_number = models.CharField(max_length=20, unique=True)
    monthly_income = models.PositiveIntegerField()
    approved_limit = models.PositiveIntegerField()
    current_debt = models.FloatField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "customers"

    def __str__(self) -> str:
        return f"{self.id} - {self.first_name} {self.last_name}"


class Loan(models.Model):
    id = models.IntegerField(primary_key=True)  # loan_id
    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE, related_name="loans"
    )
    loan_amount = models.FloatField()
    tenure = models.PositiveIntegerField(help_text="Tenure in months")
    interest_rate = models.FloatField(help_text="Annual interest rate in percent")
    monthly_installment = models.FloatField()
    emis_paid_on_time = models.PositiveIntegerField(default=0)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "loans"

    def __str__(self) -> str:
        return f"Loan {self.id} for customer {self.customer_id}"

