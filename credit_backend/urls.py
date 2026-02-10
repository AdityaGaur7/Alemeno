from django.contrib import admin
from django.urls import path

from core.views import (
    RegisterView,
    CheckEligibilityView,
    CreateLoanView,
    ViewLoanDetailView,
    ViewCustomerLoansView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("register", RegisterView.as_view()),
    path("check-eligibility", CheckEligibilityView.as_view()),
    path("create-loan", CreateLoanView.as_view()),
    path("view-loan/<int:loan_id>", ViewLoanDetailView.as_view()),
    path("view-loans/<int:customer_id>", ViewCustomerLoansView.as_view()),
]

