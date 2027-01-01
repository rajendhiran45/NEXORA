from apps.businesses.roles import RolePermission

from django.db.models import Q

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Branch, BranchAssignment
from apps.businesses.models import BusinessMember
from .serializers import BranchSerializer


class BranchViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BranchSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        from apps.businesses.access import accessible_branches
        return accessible_branches(self.request.user).select_related('business')
