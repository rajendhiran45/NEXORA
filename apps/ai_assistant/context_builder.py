
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum, Count, F
from django.utils import timezone
from config.report_dates import filter_sale_dates

from apps.businesses.models import BusinessMember
from apps.branches.models import Branch, BranchAssignment
from apps.sales.models import Sale, SaleItem
from apps.finance.models import Expense
from apps.inventory.models import Inventory


def build_business_context(user, business_id):
    from apps.businesses.access import accessible_businesses, accessible_branches
    business = accessible_businesses(user).filter(pk=business_id).first()
    if not business:
        raise PermissionError('You do not have access to this business.')
    branches = accessible_branches(user).filter(business=business, is_active=True)
    branch_ids = list(branches.values_list('id', flat=True))

    start_date = timezone.localdate() - timedelta(days=29)
    today = timezone.localdate()

    sales = filter_sale_dates(Sale.objects.filter(branch_id__in=branch_ids), start_date, today)

    expenses = Expense.objects.filter(
        branch_id__in=branch_ids,
        expense_date__gte=start_date,
        expense_date__lte=today
    )

    revenue = sales.aggregate(
        total=Sum('total_amount')
    )['total'] or Decimal('0.00')

    expense_total = expenses.aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    branch_revenue = list(
        sales.values('branch__name')
        .annotate(
            revenue=Sum('total_amount'),
            sales_count=Count('id')
        )
        .order_by('-revenue')
    )

    top_products = list(
        SaleItem.objects.filter(
            sale__in=sales
        )
        .values('product__name')
        .annotate(
            quantity_sold=Sum('quantity'),
            revenue=Sum('line_total')
        )
        .order_by('-quantity_sold')[:10]
    )

    low_stock = list(
        Inventory.objects.filter(
            branch_id__in=branch_ids,
            product__business=business,
            quantity__lte=F('reorder_level'),
            product__is_active=True
        )
        .select_related('branch', 'product')
        .values(
            'branch__name',
            'product__name',
            'quantity',
            'reorder_level'
        )[:30]
    )

    return {
        'business': business.name,
        'period': f'{start_date} to {today}',
        'accessible_branches': list(
            branches.values_list('name', flat=True)
        ),
        'total_sales': sales.count(),
        'total_revenue': str(revenue),
        'total_expenses': str(expense_total),
        'revenue_minus_expenses': str(
            revenue - expense_total
        ),
        'branch_performance': branch_revenue,
        'top_selling_products': top_products,
        'low_stock_products': low_stock,
        'important_note': (
            'Revenue minus expenses is not net profit. '
            'Cost of goods sold and other costs are not fully included.'
        )
    }
