from datetime import date
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum, Count, F, DecimalField, ExpressionWrapper
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from apps.businesses.access import accessible_branches
from apps.businesses.roles import require_feature, has_feature
from apps.sales.models import Sale, SaleItem
from apps.finance.models import Expense
from apps.notifications.models import Notification
from apps.procurement.models import PurchaseApproval
from apps.procurement.approvals import review_approval
from config.report_dates import filter_sale_dates

ZERO = Decimal('0.00')


def report_data(user, params):
    today = timezone.localdate()
    try:
        start = parse_date(params.get('start', '')) if params.get('start') else today.replace(day=1)
        end = parse_date(params.get('end', '')) if params.get('end') else today
    except ValueError:
        raise ValidationError('Choose a valid date range.')
    if not start or not end or start > end or end == date.max:
        raise ValidationError('Choose a valid date range with the start before the end.')
    branches = accessible_branches(user).select_related('business').order_by('business__name', 'name')
    sales = filter_sale_dates(Sale.objects.filter(branch__in=branches), start, end)
    expenses = Expense.objects.filter(branch__in=branches, expense_date__range=(start, end), goods_receipt__isnull=True).exclude(category__name__iexact='Inventory purchases')
    # Current product cost is an estimate for historical transactions.
    cost_expr = ExpressionWrapper(F('quantity') * F('product__cost_price'), output_field=DecimalField(max_digits=20, decimal_places=2))
    items = SaleItem.objects.filter(sale__in=sales)
    costs = {r['sale__branch_id']: r['cost'] or ZERO for r in items.values('sale__branch_id').annotate(cost=Sum(cost_expr))}
    sale_rows = {r['branch_id']: r for r in sales.values('branch_id').annotate(
        revenue=Sum('subtotal'), discount=Sum('discount_amount'), loyalty=Sum('loyalty_discount'), count=Count('id'))}
    expense_rows = {r['branch_id']: r['amount'] or ZERO for r in expenses.values('branch_id').annotate(amount=Sum('amount'))}
    rows = []
    for branch in branches:
        s = sale_rows.get(branch.pk, {})
        revenue = s.get('revenue', ZERO) - s.get('discount', ZERO) - s.get('loyalty', ZERO)
        cost = costs.get(branch.pk, ZERO)
        expense = expense_rows.get(branch.pk, ZERO)
        rows.append({'branch': branch, 'revenue': revenue, 'count': s.get('count', 0), 'cost': cost,
                     'expenses': expense, 'profit': revenue - cost - expense})
    peak = max((row['revenue'] for row in rows), default=ZERO)
    for row in rows:
        row['revenue_percent'] = round(max(ZERO, row['revenue']) * 100 / peak) if peak > 0 else 0
    products = list(items.values('product_id', 'product__name').annotate(units=Sum('quantity'), revenue=Sum('line_total'), cost=Sum(cost_expr)).order_by('-revenue')[:20])
    for p in products:
        p['margin'] = p['revenue'] - p['cost']
    totals = {key: sum((r[key] for r in rows), ZERO if key != 'count' else 0) for key in ('revenue', 'cost', 'expenses', 'profit', 'count')}
    return {'start': start, 'end': end, 'report_rows': rows, 'totals': totals, 'products': products}


@login_required
def performance(request, kind):
    if kind not in ('profit', 'branches'):
        from django.http import Http404
        raise Http404
    require_feature(request.user, 'finance')
    try:
        data = report_data(request.user, request.GET)
    except ValidationError as exc:
        data = report_data(request.user, {})
        data['error'] = exc.messages[0]
    return render(request, 'frontend/insights.html', {**data, 'kind': kind,
        'page_title': 'Profit Analytics' if kind == 'profit' else 'Branch Performance'})


@login_required
def notification_center(request):
    records = Notification.objects.filter(recipient=request.user, branch__in=accessible_branches(request.user)).select_related('branch')
    unread_count = records.filter(is_read=False).count()
    if request.GET.get('unread') == '1':
        records = records.filter(is_read=False)
    return render(request, 'frontend/notification_center.html', {'page_title': 'Notification Center',
        'notifications': records[:100], 'unread_count': unread_count})


@login_required
@require_POST
def read_notification(request, notification_id):
    record = get_object_or_404(Notification, pk=notification_id, recipient=request.user, branch__in=accessible_branches(request.user))
    record.is_read = True
    record.save(update_fields=['is_read'])
    return redirect('notification-center')


@login_required
def approval_center(request):
    require_feature(request.user, 'purchasing')
    approvals = PurchaseApproval.objects.filter(order__branch__in=accessible_branches(request.user)).select_related(
        'order__branch__business', 'order__supplier', 'requested_by', 'reviewed_by').order_by('-requested_at')
    return render(request, 'frontend/approval_center.html', {'page_title': 'Approval Center',
        'approvals': approvals[:100], 'can_review': has_feature(request.user, 'business')})


@login_required
@require_POST
def decide_approval(request, approval_id):
    require_feature(request.user, 'business')
    get_object_or_404(PurchaseApproval, pk=approval_id, order__branch__in=accessible_branches(request.user))
    try:
        review_approval(approval_id, request.user, request.POST.get('decision', ''), request.POST.get('note', '').strip())
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        messages.success(request, 'Purchase request reviewed.')
    return redirect('approval-center')
