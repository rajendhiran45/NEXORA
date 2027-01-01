import re

from apps.audit_logs.models import AuditLog
from apps.businesses.access import primary_membership
from apps.businesses.models import Business


class RequestAuditMiddleware:
    """Record application requests without capturing credentials or request bodies."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info == '/healthz/':
            return self.get_response(request)
        previous_user = request.user
        response = self.get_response(request)
        path = request.path_info
        if path.startswith(('/static/', '/favicon.ico')):
            return response
        user = request.user if request.user.is_authenticated else previous_user
        user = user if user.is_authenticated else None
        business = getattr(request, 'audit_business', None)
        if not business and user:
            member = primary_membership(user).select_related('business').first()
            business = member.business if member else None
        match = re.match(r'^/workspace/business/(\d+)/', path)
        if match and user and user.is_superuser:
            business = Business.objects.filter(pk=match.group(1)).first()
        action = {'POST': 'CREATE', 'PUT': 'UPDATE', 'PATCH': 'UPDATE', 'DELETE': 'DELETE'}.get(request.method, 'OTHER')
        if path == '/login/' and request.method == 'POST':
            action = 'LOGIN'
        if path in ('/login/', '/logout/') and request.method == 'POST' and response.status_code == 302 and user:
            AuditLog.objects.create(business=business, user=user, action='LOGIN' if path == '/login/' else 'OTHER',
                                    model_name='Account', description='Signed in.' if path == '/login/' else 'Signed out.')
        AuditLog.objects.create(
            business=business, user=user, action=action, model_name='Request',
            description=f'{request.method} {path} → {response.status_code}',
        )
        return response
