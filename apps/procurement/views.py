from apps.businesses.roles import RolePermission
from django.shortcuts import render
from rest_framework import generics, viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from apps.businesses.models import BusinessMember
from .models import Supplier, PurchaseOrder, GoodsReceipt
from .serializers import (
    SupplierSerializer,
    PurchaseOrderSerializer,
    PurchaseOrderCreateSerializer,
    GoodsReceiptSerializer,
    GoodsReceiptCreateSerializer,
)


class SupplierViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        from apps.businesses.access import accessible_businesses
        business_ids = accessible_businesses(self.request.user).values_list('pk', flat=True)

        return Supplier.objects.filter(
            business_id__in=business_ids
        )


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, RolePermission]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        from .serializers import accessible_branches

        return PurchaseOrder.objects.filter(
            branch__in=accessible_branches(self.request.user)
        ).select_related(
            'branch', 'supplier', 'created_by'
        ).prefetch_related('items__product')

    def get_serializer_class(self):
        if self.action == 'create':
            return PurchaseOrderCreateSerializer
        return PurchaseOrderSerializer

    @action(detail=True, methods=['post'], url_path='mark-ordered')
    def mark_ordered(self, request, pk=None):
        from .serializers import can_manage_procurement
        from .approvals import request_approval
        from django.core.exceptions import ValidationError as DjangoValidationError
        with transaction.atomic():
            order = PurchaseOrder.objects.select_for_update().filter(pk=self.get_object().pk).get()
            if not can_manage_procurement(request.user, order.branch):
                raise PermissionDenied()
            try:
                request_approval(order, request.user)
            except DjangoValidationError as exc:
                raise ValidationError(exc.messages)
        return Response(PurchaseOrderSerializer(order).data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        return Response(PurchaseOrderSerializer(order, context=self.get_serializer_context()).data,
                        status=status.HTTP_201_CREATED)


class GoodsReceiptCreateView(generics.CreateAPIView):
    serializer_class = GoodsReceiptCreateSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt = serializer.save()
        return Response(GoodsReceiptSerializer(receipt).data, status=status.HTTP_201_CREATED)


class GoodsReceiptListView(generics.ListAPIView):
    serializer_class = GoodsReceiptSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        from .serializers import accessible_branches

        return GoodsReceipt.objects.filter(
            purchase_order__branch__in=accessible_branches(
                self.request.user
            )
        ).prefetch_related('items__purchase_order_item__product')
