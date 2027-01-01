from apps.businesses.access import primary_membership
from rest_framework.permissions import BasePermission

ROLE_FEATURES = {
    'OWNER': {'dashboard', 'inventory', 'purchasing', 'finance', 'forecast',
              'assistant', 'activity', 'business', 'team'},
    'MANAGER': {'dashboard', 'inventory', 'purchasing', 'finance', 'forecast',
                'assistant', 'team'},
    'EMPLOYEE': {'dashboard', 'inventory', 'billing'},
}


def has_feature(user, feature):
    if not user.is_authenticated:
        return False
    if feature == 'billing':
        return not user.is_superuser and primary_membership(user).filter(role='EMPLOYEE').exists()
    if user.is_superuser:
        return True
    role = primary_membership(user).values_list('role', flat=True).first()
    return feature in ROLE_FEATURES.get(role, set())


def require_feature(user, feature):
    from django.core.exceptions import PermissionDenied
    if not has_feature(user, feature):
        raise PermissionDenied('Your role does not have access to this section.')


def api_feature(request):
    path = request.path_info
    if path.startswith('/api/workspace-records/'):
        kind = request.data.get('kind') if hasattr(request, 'data') else None
        return {'branch': 'business', 'product': 'inventory', 'customer': 'billing',
                'supplier': 'purchasing', 'category': 'finance'}.get(kind, 'business')
    if path.startswith(('/api/stock-adjustments/',)):
        return 'inventory_write'
    prefixes = (
        ('/api/stock-movements/', 'inventory'), ('/api/inventory/', 'inventory'),
        ('/api/products/', 'inventory'), ('/api/sales/', 'billing'), ('/api/customers/', 'billing'),
        ('/api/suppliers/', 'purchasing'), ('/api/purchase-orders/', 'purchasing'),
        ('/api/goods-receipts/', 'purchasing'), ('/api/expenses/', 'finance'),
        ('/api/expense-categories/', 'finance'), ('/api/finance-summary/', 'finance'),
        ('/api/ml/', 'forecast'), ('/api/assistant/', 'assistant'), ('/api/audit-logs/', 'activity'),
        ('/api/employees/', 'team'), ('/api/branches/', 'dashboard'),
        ('/api/businesses/', 'dashboard'), ('/api/dashboard/', 'dashboard'),
        ('/api/notifications/', 'dashboard'),
    )
    return next((feature for prefix, feature in prefixes if path.startswith(prefix)), None)


class RolePermission(BasePermission):
    def has_permission(self, request, view):
        feature = api_feature(request)
        if feature == 'inventory_write':
            return has_feature(request.user, 'purchasing')
        if feature == 'inventory' and request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return has_feature(request.user, 'purchasing')
        return feature is None or has_feature(request.user, feature)
