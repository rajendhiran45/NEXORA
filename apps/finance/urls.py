
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ExpenseViewSet,
    ExpenseCategoryViewSet,
    FinanceSummaryView,
)

router = DefaultRouter()
router.register('expenses', ExpenseViewSet, basename='expense')
router.register(
    'expense-categories',
    ExpenseCategoryViewSet,
    basename='expense-category'
)

urlpatterns = router.urls + [
    path('finance-summary/', FinanceSummaryView.as_view()),
]
