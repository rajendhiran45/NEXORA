from apps.businesses.roles import RolePermission

from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.sales.models import Customer, Sale
from apps.branches.models import Branch
from apps.businesses.models import BusinessMember

from .serializers import (
    CustomerSerializer,
    SaleSerializer,
    SaleCreateSerializer,
    get_accessible_branches,
)


class CustomerViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        from apps.businesses.access import accessible_businesses
        business_ids = accessible_businesses(self.request.user).values_list('pk', flat=True)

        return Customer.objects.filter(
            business_id__in=business_ids
        )


class SaleViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, RolePermission]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        return Sale.objects.filter(
            branch__in=get_accessible_branches(self.request.user)
        ).select_related(
            'branch', 'customer', 'created_by'
        ).prefetch_related('items__product')

    def get_serializer_class(self):
        if self.action == 'create':
            return SaleCreateSerializer
        return SaleSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sale = serializer.save()

        return Response(
            SaleSerializer(sale).data,
            status=status.HTTP_201_CREATED
        )
