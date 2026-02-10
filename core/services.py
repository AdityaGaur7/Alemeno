import datetime
from dataclasses import dataclass

from django.db.models import Sum

from .models import Customer


def calculate_emi(principal: float, annual_rate: float, tenure_months: int) -> float:
    """
    Compound-interest EMI calculation.
    EMI = P * r * (1 + r)^n / ((1 + r)^n - 1)
    where r = monthly_rate, n = tenure_months.
    """
    monthly_rate = annual_rate / (12 * 100)
    if monthly_rate == 0:
        return round(principal / tenure_months, 2)

    n = tenure_months
    numerator = principal * monthly_rate * (1 + monthly_rate) ** n
    denominator = (1 + monthly_rate) ** n - 1
    return round(numerator / denominator, 2)


def round_to_nearest_lakh(amount: float) -> int:
    # 1 lakh = 100000
    return int(round(amount / 100000.0) * 100000)


@dataclass
class EligibilityResult:
    approved: bool
    credit_score: int
    interest_rate: float
    corrected_interest_rate: float
    tenure: int
    monthly_installment: float
    rejection_reason: str | None = None


def compute_credit_score(customer: Customer) -> int:
    """
    Heuristic scoring in [0, 100] using:
    - past loans paid on time
    - number of past loans
    - loan activity in current year
    - total approved volume
    - if current principal > approved limit => 0
    """
    from .models import Loan  # local import to avoid circular

    today = datetime.date.today()
    loans = customer.loans.all()

    current_loans = loans.filter(end_date__gte=today, is_active=True)
    current_principal = current_loans.aggregate(s=Sum("loan_amount"))["s"] or 0

    if current_principal > customer.approved_limit:
        return 0

    total_loans = loans.count()
    if total_loans == 0:
        # New customer: moderate score
        return 45

    total_emis_on_time = loans.aggregate(s=Sum("emis_paid_on_time"))["s"] or 0
    total_scheduled_emis = loans.aggregate(s=Sum("tenure"))["s"] or 0
    on_time_ratio = (
        total_emis_on_time / total_scheduled_emis if total_scheduled_emis > 0 else 0
    )

    current_year_loans = loans.filter(start_date__year=today.year).count()
    total_approved_volume = loans.aggregate(s=Sum("loan_amount"))["s"] or 0

    score = 40  # base

    # i. Past loans paid on time (max +35)
    score += int(on_time_ratio * 35)

    # ii. Number of loans (max +10)
    score += min(total_loans * 2, 10)

    # iii. Loan activity in current year (max +10)
    score += min(current_year_loans * 3, 10)

    # iv. Loan approved volume (max +5)
    score += min(int(total_approved_volume / 1_000_000), 5)

    return max(0, min(100, score))


def check_loan_eligibility(
    customer: Customer,
    requested_amount: float,
    requested_interest_rate: float,
    tenure_months: int,
) -> EligibilityResult:
    """
    Implements the rules from the assignment, including:
    - credit score slabs
    - max 50% income to EMIs
    - correcting interest rate if too low for slab.
    """
    from .models import Loan  # local import

    today = datetime.date.today()

    active_loans = customer.loans.filter(end_date__gte=today, is_active=True)
    current_emi_sum = (
        active_loans.aggregate(s=Sum("monthly_installment"))["s"] or 0.0
    )

    if current_emi_sum > 0.5 * customer.monthly_income:
        return EligibilityResult(
            approved=False,
            credit_score=0,
            interest_rate=requested_interest_rate,
            corrected_interest_rate=requested_interest_rate,
            tenure=tenure_months,
            monthly_installment=0.0,
            rejection_reason="Existing EMIs exceed 50% of monthly income",
        )

    credit_score = compute_credit_score(customer)

    min_rate_required: float | None = None
    approved = False

    if credit_score > 50:
        approved = True
    elif 30 < credit_score <= 50:
        min_rate_required = 12.0
        approved = requested_interest_rate >= min_rate_required
    elif 10 < credit_score <= 30:
        min_rate_required = 16.0
        approved = requested_interest_rate >= min_rate_required
    else:
        return EligibilityResult(
            approved=False,
            credit_score=credit_score,
            interest_rate=requested_interest_rate,
            corrected_interest_rate=requested_interest_rate,
            tenure=tenure_months,
            monthly_installment=0.0,
            rejection_reason="Credit score too low",
        )

    corrected_rate = requested_interest_rate
    if min_rate_required is not None and requested_interest_rate < min_rate_required:
        corrected_rate = min_rate_required

    if not approved:
        return EligibilityResult(
            approved=False,
            credit_score=credit_score,
            interest_rate=requested_interest_rate,
            corrected_interest_rate=corrected_rate,
            tenure=tenure_months,
            monthly_installment=0.0,
            rejection_reason="Interest rate too low for credit slab",
        )

    emi = calculate_emi(requested_amount, corrected_rate, tenure_months)

    if current_emi_sum + emi > 0.5 * customer.monthly_income:
        return EligibilityResult(
            approved=False,
            credit_score=credit_score,
            interest_rate=requested_interest_rate,
            corrected_interest_rate=corrected_rate,
            tenure=tenure_months,
            monthly_installment=emi,
            rejection_reason="New EMI would exceed 50% of monthly income",
        )

    return EligibilityResult(
        approved=True,
        credit_score=credit_score,
        interest_rate=requested_interest_rate,
        corrected_interest_rate=corrected_rate,
        tenure=tenure_months,
        monthly_installment=emi,
    )

