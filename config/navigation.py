from django.shortcuts import redirect
from django.urls import reverse


class WorkspaceNavigationMiddleware:
    """Send browser visits to collection URLs to their workspace screens."""
    pages = {
        '/api/inventory/': 'inventory',
        '/api/products/': 'inventory',
        '/api/stock-movements/': 'inventory',
        '/api/sales/': 'sales',
        '/api/customers/': 'sales',
        '/api/purchase-orders/': 'procurement',
        '/api/suppliers/': 'procurement',
        '/api/goods-receipts/': 'procurement',
        '/api/expenses/': 'finance',
        '/api/expense-categories/': 'finance',
        '/api/branches/': 'branches',
        '/api/businesses/': 'branches',
        '/api/audit-logs/': 'activity',
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        page = self.pages.get(request.path_info)
        accepts_html = 'text/html' in request.headers.get('Accept', '')
        navigation = request.headers.get('Sec-Fetch-Mode') == 'navigate'
        if page and request.method == 'GET' and (navigation or accepts_html) and not request.GET.get('format'):
            return redirect(reverse('workspace-page', kwargs={'page': page}))
        return self.get_response(request)
