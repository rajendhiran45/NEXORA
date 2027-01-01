from apps.businesses.roles import RolePermission
from config.report_dates import filter_sale_dates

from decimal import Decimal

from django.db.models import Sum, Value
from django.db.models.functions import Coalesce
from django.utils.dateparse import parse_date

from rest_framework import generics, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.businesses.models import BusinessMember
from apps.sales.models import Sale

from .models import Expense, ExpenseCategory
from .serializers import (
    ExpenseSerializer,
    ExpenseCategorySerializer,
    accessible_branches,
)


class ExpenseCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ExpenseCategorySerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        from apps.businesses.access import accessible_businesses
        business_ids = accessible_businesses(self.request.user).values_list('pk', flat=True)

        return ExpenseCategory.objects.filter(
            business_id__in=business_ids
        )


class ExpenseViewSet(viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    permission_classes = [IsAuthenticated, RolePermission]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        return Expense.objects.filter(
            branch__in=accessible_branches(self.request.user)
        ).select_related(
            'branch',
            'category',
            'recorded_by'
        )


class FinanceSummaryView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated, RolePermission]

    def get(self, request):
        branches = accessible_branches(request.user)

        start_date = parse_date(
            request.query_params.get('start_date', '')
        )
        end_date = parse_date(
            request.query_params.get('end_date', '')
        )

        if request.query_params.get('start_date') and start_date is None:
            raise ValidationError({
                'start_date': 'Use YYYY-MM-DD format.'
            })

        if request.query_params.get('end_date') and end_date is None:
            raise ValidationError({
                'end_date': 'Use YYYY-MM-DD format.'
            })

        if start_date and end_date and start_date > end_date:
            raise ValidationError({
                'date_range': 'Start date cannot be after end date.'
            })

        sales = Sale.objects.filter(branch__in=branches)
        expenses = Expense.objects.filter(branch__in=branches)

        sales = filter_sale_dates(sales, start_date, end_date)

        if start_date:
            expenses = expenses.filter(expense_date__gte=start_date)

        if end_date:
            expenses = expenses.filter(expense_date__lte=end_date)

        revenue = sales.aggregate(
            total=Coalesce(
                Sum('total_amount'),
                Value(Decimal('0.00'))
            )
        )['total']

        expense_total = expenses.aggregate(
            total=Coalesce(
                Sum('amount'),
                Value(Decimal('0.00'))
            )
        )['total']

        return Response({
            'total_sales': sales.count(),
            'total_revenue': revenue,
            'total_expenses': expense_total,
            'revenue_minus_expenses': revenue - expense_total,
            'note': (
                'Revenue minus recorded expenses is not net profit. '
                'Cost of goods sold, taxes and other costs are not '
                'fully accounted for.'
            )
        })
