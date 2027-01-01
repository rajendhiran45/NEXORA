from apps.businesses.roles import RolePermission
from django.db import transaction
from uuid import uuid4
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.businesses.models import BusinessMember
from apps.inventory.serializers import ProductSerializer
from apps.sales.serializers import CustomerSerializer
from apps.procurement.serializers import SupplierSerializer
from apps.finance.serializers import ExpenseCategorySerializer
from apps.branches.serializers import BranchSerializer
from apps.audit_logs.services import create_audit_log

CATALOG = {
    'product': ProductSerializer,
    'customer': CustomerSerializer,
    'supplier': SupplierSerializer,
    'category': ExpenseCategorySerializer,
    'branch': BranchSerializer,
}


class WorkspaceRecordView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]

    @transaction.atomic
    def post(self, request):
        kind = request.data.get('kind')
        if not isinstance(kind, str) or kind not in CATALOG:
            raise serializers.ValidationError({'kind': 'Choose a supported record type.'})
        data = request.data.get('record')
        if not isinstance(data, dict):
            raise serializers.ValidationError({'record': 'Provide a record object.'})
        data = data.copy()
        branch = None
        initial_quantity = reorder_level = None
        if kind in ('product', 'supplier', 'category') and 'branch' in data:
            from apps.branches.models import Branch
            from apps.businesses.access import accessible_branches
            from apps.procurement.serializers import can_manage_procurement
            try:
                branch = accessible_branches(request.user).get(pk=data.pop('branch'), is_active=True)
            except (Branch.DoesNotExist, ValueError, TypeError):
                raise serializers.ValidationError({'branch': 'Choose an accessible branch.'})
            if not can_manage_procurement(request.user, branch):
                from rest_framework.exceptions import PermissionDenied
                raise PermissionDenied('You cannot manage this branch.')
            data['business'] = branch.business_id
        if kind == 'product':
            initial_quantity = serializers.IntegerField(min_value=0).run_validation(data.pop('initial_quantity', 0))
            reorder_level = serializers.IntegerField(min_value=0).run_validation(data.pop('reorder_level', 10))
            if not data.get('sku', '').strip():
                data['sku'] = 'PRD-' + uuid4().hex[:12].upper()
        serializer = CATALOG[kind](data=data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        business = serializer.validated_data.get('business')
        from apps.businesses.access import accessible_businesses
        if business and not accessible_businesses(request.user).filter(pk=business.pk).exists():
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied()
        roles = ['OWNER'] if kind == 'branch' else ['OWNER', 'MANAGER']
        if not business or (not request.user.is_superuser and not BusinessMember.objects.filter(
            user=request.user, business=business, is_active=True, role__in=roles
        ).exists()):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('You cannot manage records for this business.')
        obj = serializer.save()
        if kind == 'product' and branch:
            from apps.inventory.models import Inventory, StockMovement
            stock = Inventory.objects.create(branch=branch, product=obj, quantity=initial_quantity, reorder_level=reorder_level)
            if initial_quantity:
                StockMovement.objects.create(inventory=stock, movement_type='IN', quantity=initial_quantity,
                                             reference='OPENING-STOCK')
        create_audit_log(business, request.user, 'CREATE', type(obj).__name__, obj.pk,
                         f'{type(obj).__name__} #{obj.pk} created.')
        return Response(serializer.data, status=201)


class StockAdjustmentView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]

    @transaction.atomic
    def post(self, request):
        from apps.inventory.models import Inventory, Product, StockMovement
        from apps.branches.models import Branch
        class Input(serializers.Serializer):
            branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.filter(is_active=True))
            product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
            quantity = serializers.IntegerField(min_value=0)
            reorder_level = serializers.IntegerField(min_value=0, default=10)
            notes = serializers.CharField(required=False, allow_blank=True)
        data = Input(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        branch, product = values['branch'], values['product']
        if branch.business_id != product.business_id:
            raise serializers.ValidationError('Product and branch must belong to the same business.')
        if not request.user.is_superuser and not BusinessMember.objects.filter(user=request.user, business_id=branch.business_id,
                                             is_active=True, role__in=['OWNER', 'MANAGER']).exists():
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied()
        from apps.procurement.serializers import can_manage_procurement
        if not can_manage_procurement(request.user, branch):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied()
        stock, _ = Inventory.objects.get_or_create(branch=branch, product=product)
        stock = Inventory.objects.select_for_update().get(pk=stock.pk)
        delta = values['quantity'] - stock.quantity
        stock.quantity = values['quantity']
        stock.reorder_level = values['reorder_level']
        stock.save()
        StockMovement.objects.create(inventory=stock, movement_type='ADJUSTMENT',
                                     quantity=abs(delta), notes=values.get('notes', ''),
                                     reference='INCREASE' if delta >= 0 else 'DECREASE')
        create_audit_log(branch.business, request.user, 'UPDATE', 'Inventory', stock.pk,
                         f'Stock adjusted for {product.name}.')
        from apps.notifications.tasks import generate_low_stock_notification
        transaction.on_commit(lambda: generate_low_stock_notification.delay(stock.pk), robust=True)
        return Response({'id': stock.pk, 'quantity': stock.quantity}, status=200)
