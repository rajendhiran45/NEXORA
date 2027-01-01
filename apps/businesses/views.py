from apps.businesses.roles import RolePermission

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Business
from .serializers import BusinessSerializer


class BusinessViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BusinessSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        from apps.businesses.access import accessible_businesses
        return accessible_businesses(self.request.user)
