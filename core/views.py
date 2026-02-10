from datetime import date

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Customer, Loan
from .serializers import (
    RegisterCustomerRequestSerializer,
    CustomerResponseSerializer,
    CheckEligibilityRequestSerializer,
    CheckEligibilityResponseSerializer,
    CreateLoanRequestSerializer,
    CreateLoanResponseSerializer,
    LoanDetailSerializer,
    CustomerLoanItemSerializer,
)
from .services import round_to_nearest_lakh, check_loan_eligibility


class RegisterView(APIView):
    """POST /register"""

    def post(self, request):
        serializer = RegisterCustomerRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        monthly_income = data["monthly_income"]
        approved_limit = round_to_nearest_lakh(36 * monthly_income)

        customer = Customer.objects.create(
            first_name=data["first_name"],
            last_name=data["last_name"],
            age=data["age"],
            monthly_income=monthly_income,
            phone_number=data["phone_number"],
            approved_limit=approved_limit,
        )

        resp = CustomerResponseSerializer(customer)
        return Response(resp.data, status=status.HTTP_201_CREATED)


class CheckEligibilityView(APIView):
    """POST /check-eligibility"""

    def post(self, request):
        serializer = CheckEligibilityRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        customer = get_object_or_404(Customer, id=data["customer_id"])

        result = check_loan_eligibility(
            customer=customer,
            requested_amount=data["loan_amount"],
            requested_interest_rate=data["interest_rate"],
            tenure_months=data["tenure"],
        )

        response_data = {
            "customer_id": customer.id,
            "approval": result.approved,
            "interest_rate": data["interest_rate"],
            "corrected_interest_rate": result.corrected_interest_rate,
            "tenure": result.tenure,
            "monthly_installment": result.monthly_installment,
        }
        resp_serializer = CheckEligibilityResponseSerializer(response_data)
        return Response(resp_serializer.data, status=status.HTTP_200_OK)


class CreateLoanView(APIView):
    """POST /create-loan"""

    def post(self, request):
        serializer = CreateLoanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        customer = get_object_or_404(Customer, id=data["customer_id"])

        eligibility = check_loan_eligibility(
            customer=customer,
            requested_amount=data["loan_amount"],
            requested_interest_rate=data["interest_rate"],
            tenure_months=data["tenure"],
        )

        if not eligibility.approved:
            resp = CreateLoanResponseSerializer(
                {
                    "loan_id": None,
                    "customer_id": customer.id,
                    "loan_approved": False,
                    "message": eligibility.rejection_reason or "Loan not approved",
                    "monthly_installment": eligibility.monthly_installment,
                }
            )
            return Response(resp.data, status=status.HTTP_200_OK)

        # Simple way to get a numeric loan_id if we ever switch to AutoField:
        loan = Loan.objects.create(
            customer=customer,
            loan_amount=data["loan_amount"],
            tenure=data["tenure"],
            interest_rate=eligibility.corrected_interest_rate,
            monthly_installment=eligibility.monthly_installment,
            emis_paid_on_time=0,
            start_date=date.today(),
            end_date=date.today().replace(
                year=date.today().year + data["tenure"] // 12
            ),
            is_active=True,
        )

        resp = CreateLoanResponseSerializer(
            {
                "loan_id": loan.id,
                "customer_id": customer.id,
                "loan_approved": True,
                "message": "Loan approved",
                "monthly_installment": loan.monthly_installment,
            }
        )
        return Response(resp.data, status=status.HTTP_201_CREATED)


class ViewLoanDetailView(APIView):
    """GET /view-loan/<loan_id>"""

    def get(self, request, loan_id: int):
        loan = get_object_or_404(Loan, id=loan_id)
        customer = loan.customer

        data = {
            "loan_id": loan.id,
            "customer": {
                "id": customer.id,
                "first_name": customer.first_name,
                "last_name": customer.last_name,
                "phone_number": customer.phone_number,
                "age": customer.age,
            },
            "loan_amount": loan.loan_amount,
            "interest_rate": loan.interest_rate,
            "monthly_installment": loan.monthly_installment,
            "tenure": loan.tenure,
        }

        serializer = LoanDetailSerializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ViewCustomerLoansView(APIView):
    """GET /view-loans/<customer_id>"""

    def get(self, request, customer_id: int):
        customer = get_object_or_404(Customer, id=customer_id)
        today = date.today()

        loans = customer.loans.filter(end_date__gte=today, is_active=True)

        items = []
        for loan in loans:
            repayments_left = max(loan.tenure - loan.emis_paid_on_time, 0)
            items.append(
                {
                    "loan_id": loan.id,
                    "loan_amount": loan.loan_amount,
                    "interest_rate": loan.interest_rate,
                    "monthly_installment": loan.monthly_installment,
                    "repayments_left": repayments_left,
                }
            )

        serializer = CustomerLoanItemSerializer(items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

