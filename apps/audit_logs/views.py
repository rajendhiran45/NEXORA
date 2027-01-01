from apps.businesses.roles import RolePermission
from django.shortcuts import render

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.businesses.models import BusinessMember
from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        from apps.businesses.access import accessible_businesses
        business_ids = accessible_businesses(self.request.user).values_list('pk', flat=True)

        if self.request.user.is_superuser:
            return AuditLog.objects.select_related('user', 'business')
        return AuditLog.objects.filter(
            business_id__in=business_ids
        ).select_related('user', 'business')
