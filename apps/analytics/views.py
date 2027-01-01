from apps.businesses.roles import RolePermission
from django.shortcuts import render

from decimal import Decimal

from django.db.models import (
    Sum, Count, F, Value, DecimalField, ExpressionWrapper
)
from django.db.models.functions import Coalesce
from config.report_dates import filter_sale_dates, local_day
from django.utils.dateparse import parse_date

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.branches.models import Branch
from apps.businesses.models import BusinessMember
from apps.inventory.models import Product, Inventory
from apps.sales.models import Sale, SaleItem
from apps.finance.models import Expense
from django.db.models import Q
from apps.branches.models import BranchAssignment


def accessible_branches(user):
    from apps.businesses.access import accessible_branches
    return accessible_branches(user)


class DashboardView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]

    def get(self, request):
        branches = accessible_branches(request.user)

        start_date = parse_date(
            request.query_params.get('start_date', '')
        )
        end_date = parse_date(
            request.query_params.get('end_date', '')
        )

        if request.query_params.get('start_date') and not start_date:
            raise ValidationError({'start_date': 'Use YYYY-MM-DD format.'})

        if request.query_params.get('end_date') and not end_date:
            raise ValidationError({'end_date': 'Use YYYY-MM-DD format.'})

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

        zero = Value(
            Decimal('0.00'),
            output_field=DecimalField(max_digits=14, decimal_places=2)
        )

        sales_summary = sales.aggregate(
            total_revenue=Coalesce(Sum('total_amount'), zero),
            total_sales=Count('id')
        )

        expense_total = expenses.aggregate(
            total=Coalesce(Sum('amount'), zero)
        )['total']

        branch_performance = list(
            sales.values('branch__id', 'branch__name')
            .annotate(
                revenue=Coalesce(Sum('total_amount'), zero),
                sales_count=Count('id')
            )
            .order_by('-revenue')
        )

        top_products = list(
            SaleItem.objects.filter(
                sale__in=sales
            )
            .values('product__id', 'product__name')
            .annotate(
                quantity_sold=Sum('quantity'),
                revenue=Coalesce(Sum('line_total'), zero)
            )
            .order_by('-quantity_sold')[:10]
        )

        inventory = Inventory.objects.filter(
            branch__in=branches,
            product__is_active=True
        ).select_related('branch', 'product')

        low_stock = list(
            inventory.filter(
                quantity__lte=F('reorder_level')
            ).values(
                'id',
                'branch__name',
                'product__name',
                'quantity',
                'reorder_level'
            )
        )

        inventory_value = inventory.aggregate(
            total=Coalesce(
                Sum(
                    ExpressionWrapper(
                        F('quantity') * F('product__cost_price'),
                        output_field=DecimalField(
                            max_digits=18, decimal_places=2
                        )
                    )
                ),
                zero
            )
        )['total']

        # MySQL CONVERT_TZ returns NULL when timezone tables are absent.
        # Group in the application so local month boundaries remain correct.
        months = {}
        for created_at, amount in sales.order_by().values_list('created_at', 'total_amount').iterator(chunk_size=2000):
            month = local_day(created_at).replace(day=1).isoformat()
            row = months.setdefault(month, {'month': month, 'revenue': Decimal('0.00'), 'sales_count': 0})
            row['revenue'] += amount
            row['sales_count'] += 1
        monthly_sales = [months[key] for key in sorted(months)]

        from apps.businesses.roles import has_feature
        can_view_finance = has_feature(request.user, 'finance')
        return Response({
            'summary': {
                'total_sales': sales_summary['total_sales'],
                'total_revenue': sales_summary['total_revenue'],
                'total_expenses': expense_total if can_view_finance else None,
                'revenue_minus_expenses': (
                    (sales_summary['total_revenue'] - expense_total) if can_view_finance else None
                ),
                'inventory_value': inventory_value if can_view_finance else None,
            },
            'branch_performance': branch_performance,
            'top_products': top_products,
            'low_stock': low_stock,
            'monthly_sales': monthly_sales,
            'note': (
                'Revenue minus expenses is not net profit. '
                'Inventory value is based on current quantity '
                'multiplied by product cost price.'
            )
        })
