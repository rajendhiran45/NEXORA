from apps.businesses.roles import RolePermission
from django.shortcuts import render

# Create your views here.

from django.db.models import Q
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.businesses.models import BusinessMember
from apps.branches.models import BranchAssignment

from .models import Product, Inventory, StockMovement
from .serializers import (
    ProductSerializer,
    InventorySerializer,
    StockMovementSerializer,
)


def accessible_businesses(user):
    from apps.businesses.access import accessible_businesses
    return accessible_businesses(user).values_list("pk", flat=True)


def accessible_branches(user):
    from apps.businesses.access import accessible_branches
    return accessible_branches(user)


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        return Product.objects.filter(
            business_id__in=accessible_businesses(self.request.user)
        )


class InventoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = InventorySerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        return Inventory.objects.filter(
            branch_id__in=accessible_branches(self.request.user)
        ).select_related('branch', 'product')


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StockMovementSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        return StockMovement.objects.filter(
            inventory__branch_id__in=accessible_branches(
                self.request.user
            )
        ).select_related('inventory')
