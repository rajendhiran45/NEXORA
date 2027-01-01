from datetime import timedelta
from decimal import Decimal, ROUND_CEILING
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction, IntegrityError
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from rest_framework.exceptions import ValidationError as APIValidationError
from apps.businesses.access import accessible_branches
from apps.businesses.roles import has_feature, require_feature
from apps.inventory.models import Inventory, Product
from apps.sales.models import Sale, SaleItem
from apps.procurement.models import PurchaseOrderItem, Supplier
from apps.procurement.serializers import PurchaseOrderCreateSerializer, can_manage_procurement
from apps.audit_logs.services import create_audit_log


def ceiling(value):
    return int(Decimal(value).to_integral_value(rounding=ROUND_CEILING))


def reorder_suggestions(user):
    branches = accessible_branches(user).filter(is_active=True)
    stock = list(Inventory.objects.filter(branch__in=branches, product__is_active=True).select_related('branch__business', 'product'))
    since = timezone.now() - timedelta(days=30)
    sales = {(r['sale__branch_id'], r['product_id']): r['units'] for r in SaleItem.objects.filter(
        sale__branch__in=branches, sale__created_at__gte=since).values('sale__branch_id', 'product_id').annotate(units=Sum('quantity'))}
    incoming = {}
    for item in PurchaseOrderItem.objects.filter(purchase_order__branch__in=branches).filter(
            Q(purchase_order__status__in=['ORDERED', 'PARTIAL']) |
            Q(purchase_order__status='DRAFT', purchase_order__approval__status='PENDING') |
            Q(purchase_order__status='DRAFT', purchase_order__approval__isnull=True)).values(
                'purchase_order__branch_id', 'product_id', 'quantity', 'received_quantity'):
        key = (item['purchase_order__branch_id'], item['product_id'])
        incoming[key] = incoming.get(key, 0) + max(0, item['quantity'] - item['received_quantity'])
    results = []
    for row in stock:
        key = (row.branch_id, row.product_id)
        units = sales.get(key, 0); on_order = incoming.get(key, 0)
        rate = Decimal(units) / 30
        trigger = max(row.reorder_level, ceiling(rate * 7))
        target = max(row.reorder_level * 2, ceiling(rate * 21))
        position = row.quantity + on_order
        if position <= trigger and target > position:
            results.append({'stock': row, 'sold': units, 'incoming': on_order, 'trigger': trigger,
                            'suggested': target-position, 'can_order': can_manage_procurement(user, row.branch)})
    return sorted(results, key=lambda r: (r['stock'].quantity + r['incoming'] > 0, r['stock'].branch.name, r['stock'].product.name))


@login_required
@require_http_methods(['GET', 'POST'])
def smart_reordering(request):
    require_feature(request.user, 'purchasing')
    if request.method == 'POST':
        try:
            stock_id = int(request.POST.get('stock', ''))
            supplier_id = int(request.POST.get('supplier', ''))
            quantity = int(request.POST.get('quantity', ''))
            if not 1 <= quantity <= 1000000: raise ValueError
        except (ValueError, TypeError):
            messages.error(request, 'Choose a valid supplier and quantity.')
            return redirect('smart-reordering')
        with transaction.atomic():
            stock = get_object_or_404(Inventory.objects.select_for_update().select_related('branch__business', 'product'),
                                      pk=stock_id, branch__in=accessible_branches(request.user))
            if not can_manage_procurement(request.user, stock.branch): raise PermissionDenied
            suggestion = next((r for r in reorder_suggestions(request.user) if r['stock'].pk == stock.pk), None)
            supplier = Supplier.objects.filter(pk=supplier_id, business_id=stock.branch.business_id).first()
            if not suggestion or not supplier or quantity > suggestion['suggested']:
                messages.error(request, 'The suggestion changed or the supplier is invalid. Refresh and review the quantity.')
                return redirect('smart-reordering')
            serializer = PurchaseOrderCreateSerializer(data={'branch': stock.branch_id, 'supplier': supplier.pk,
                'items': [{'product': stock.product_id, 'quantity': quantity, 'unit_cost': str(stock.product.cost_price)}]},
                context={'request': request})
            try:
                serializer.is_valid(raise_exception=True)
                order = serializer.save()
            except APIValidationError:
                messages.error(request, 'The order could not be created. Check the product cost and supplier.')
            else:
                messages.success(request, f'Purchase order #{order.pk} submitted for approval.')
        return redirect('smart-reordering')
    suggestions = reorder_suggestions(request.user)
    suppliers = list(Supplier.objects.filter(business_id__in={r['stock'].branch.business_id for r in suggestions}).order_by('name'))
    for row in suggestions:
        row['suppliers'] = [s for s in suppliers if s.business_id == row['stock'].branch.business_id]
    return render(request, 'frontend/smart_reordering.html', {'page_title': 'Smart Reordering', 'suggestions': suggestions})


@login_required
def invoice_pdf(request, sale_id):
    if not (has_feature(request.user, 'billing') or has_feature(request.user, 'finance')):
        raise PermissionDenied
    sale = get_object_or_404(Sale.objects.select_related('branch__business', 'customer'), pk=sale_id,
                             branch__in=accessible_branches(request.user))
    from apps.sales.invoice_pdf import build_invoice
    response = HttpResponse(build_invoice(sale), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="NEXORA-invoice-{sale.pk}.pdf"'
    response['Cache-Control'] = 'private, no-store'
    return response


@login_required
def invoice_archive(request):
    if not (has_feature(request.user, 'billing') or has_feature(request.user, 'finance')): raise PermissionDenied
    sales = Sale.objects.filter(branch__in=accessible_branches(request.user)).select_related('branch', 'customer').order_by('-pk')
    page = Paginator(sales, 30).get_page(request.GET.get('page'))
    return render(request, 'frontend/invoice_archive.html', {'page_title': 'Invoice PDFs', 'page_obj': page})


@login_required
@require_http_methods(['GET', 'POST'])
def barcode_lookup(request):
    require_feature(request.user, 'inventory')
    branches = accessible_branches(request.user).filter(is_active=True).select_related('business')
    branch_id = request.POST.get('branch') if request.method == 'POST' else request.GET.get('branch')
    branch = branches.filter(pk=branch_id).first() if branch_id and str(branch_id).isdigit() else None
    matches = []
    code = (request.GET.get('code') or '').strip()[:80]
    if request.method == 'POST':
        if not branch or not has_feature(request.user, 'purchasing') or not can_manage_procurement(request.user, branch):
            raise PermissionDenied
        stock = get_object_or_404(Inventory.objects.select_related('product'), pk=request.POST.get('stock'), branch=branch)
        barcode = (request.POST.get('barcode') or '').strip()
        if len(barcode) > 80:
            messages.error(request, 'Barcode must be at most 80 characters.')
        else:
            try:
                with transaction.atomic():
                    product = Product.objects.select_for_update().get(pk=stock.product_id)
                    product.barcode = barcode or None
                    product.full_clean()
                    product.save(update_fields=['barcode'])
                    create_audit_log(branch.business, request.user, 'UPDATE', 'Product', product.pk, f'Barcode updated for {product.name}.')
            except (ValidationError, IntegrityError):
                messages.error(request, 'This barcode is already assigned or invalid.')
            else:
                messages.success(request, 'Barcode saved.')
        return redirect(f'/workspace/barcodes/?branch={branch.pk}')
    if branch:
        stocks = Inventory.objects.filter(branch=branch, product__is_active=True).select_related('product')
        matches = stocks.filter(Q(product__barcode__iexact=code) | Q(product__sku__iexact=code)) if code else stocks.order_by('product__name')[:100]
    return render(request, 'frontend/barcodes.html', {'page_title': 'Barcode Scanner', 'branches': branches, 'branch': branch,
        'code': code, 'matches': matches, 'can_edit': bool(branch and has_feature(request.user, 'purchasing') and can_manage_procurement(request.user, branch))})
