from apps.inventory.models import Inventory, Product
from apps.sales.models import Sale
from apps.procurement.models import PurchaseOrder
from apps.finance.models import Expense
from apps.audit_logs.models import AuditLog
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch
from apps.sales.serializers import get_accessible_branches


def workspace_data(user, page, include_requests=False):
    branches = get_accessible_branches(user)
    from apps.businesses.access import accessible_businesses
    businesses = accessible_businesses(user).values_list('pk', flat=True)
    if page == 'forecasting':
        return {'forecast_branches': branches.filter(is_active=True).select_related('business'),
                'forecast_products': Product.objects.filter(business_id__in=businesses, is_active=True).order_by('name')}
    if page == 'assistant':
        return {'assistant_businesses': accessible_businesses(user).order_by('name')}
    if page == 'branches':
        return {'businesses': Business.objects.filter(pk__in=businesses),
                'branches': branches.select_related('business')}
    definitions = {
        'inventory': (['Product', 'Branch', 'Available', 'Reorder level'],
                      Inventory.objects.filter(branch__in=branches).select_related('product', 'branch'),
                      lambda x: [x.product.name, x.branch.name, x.quantity, x.reorder_level]),
        'sales': (['Sale', 'Branch', 'Customer', 'Total', 'Date'],
                  Sale.objects.filter(branch__in=branches).select_related('branch', 'customer'),
                  lambda x: [x.pk, x.branch.name, x.customer.name if x.customer else 'Walk-in', x.total_amount, x.created_at]),
        'procurement': (['Order', 'Supplier', 'Branch', 'Status', 'Total'],
                        PurchaseOrder.objects.filter(branch__in=branches).select_related('supplier', 'branch'),
                        lambda x: [x.pk, x.supplier.name, x.branch.name, x.get_status_display(), x.total_amount]),
        'finance': (['Description', 'Branch', 'Category', 'Amount', 'Date'],
                    Expense.objects.filter(branch__in=branches).select_related('branch', 'category'),
                    lambda x: [x.description, x.branch.name, x.category.name, x.amount, x.expense_date]),
        'activity': (['Action', 'Module', 'Description', 'By', 'Time'],
                     AuditLog.objects.filter(business_id__in=businesses),
                     lambda x: [x.get_action_display(), x.model_name, x.description, x.user.username if x.user else 'System', x.created_at]),
    }
    if page not in definitions:
        return {}
    columns, records, format_row = definitions[page]
    if page == 'activity' and user.is_superuser:
        records = AuditLog.objects.all()
    if page == 'activity':
        records = records.select_related('user')
        if not include_requests:
            records = records.exclude(model_name='Request')
    data = {'columns': columns, 'rows': [format_row(record) for record in records.order_by('-pk')[:100]]}
    if page == 'procurement':
        data['draft_orders'] = PurchaseOrder.objects.filter(branch__in=branches, status='DRAFT', approval__isnull=True).select_related('branch', 'supplier')
    if page == 'inventory':
        data['products'] = Product.objects.filter(business_id__in=businesses).order_by('name')[:100]
    return data
