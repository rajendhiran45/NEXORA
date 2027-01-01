
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from rest_framework import serializers

from apps.businesses.models import BusinessMember
from apps.branches.models import Branch, BranchAssignment
from apps.inventory.models import Product, Inventory, StockMovement
from apps.audit_logs.services import create_audit_log
from .models import (
    Supplier, PurchaseOrder, PurchaseOrderItem,
    GoodsReceipt, GoodsReceiptItem
)


def accessible_branches(user):
    from apps.businesses.access import accessible_branches
    return accessible_branches(user)

def can_manage_procurement(user, branch):
    if user.is_superuser:
        return True
    from apps.businesses.access import accessible_businesses
    if not accessible_businesses(user).filter(pk=branch.business_id).exists():
        return False
    memberships = BusinessMember.objects.filter(
        user=user,
        business=branch.business,
        is_active=True
    )

    # Business owners can manage procurement across all branches.
    if memberships.filter(role='OWNER').exists():
        return True

    # Managers can manage procurement only in assigned branches.
    return branch.manager_id in memberships.filter(role='MANAGER').values_list('pk', flat=True)


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class PurchaseOrderItemInputSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True)
    )
    quantity = serializers.IntegerField(min_value=1)
    unit_cost = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal('0.01')
    )


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='product.name', read_only=True
    )

    class Meta:
        model = PurchaseOrderItem
        fields = [
            'id', 'product', 'product_name', 'quantity',
            'received_quantity', 'unit_cost', 'line_total'
        ]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    items = PurchaseOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = '__all__'


class PurchaseOrderCreateSerializer(serializers.Serializer):
    branch = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.all()
    )
    supplier = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.all()
    )
    items = PurchaseOrderItemInputSerializer(many=True)

    def validate(self, attrs):
        branch = attrs['branch']
        supplier = attrs['supplier']
        items = attrs['items']
        user = self.context['request'].user

        if not can_manage_procurement(user, branch):
            raise serializers.ValidationError(
                'Only business owners and assigned branch managers '
                'can create purchase orders.'
            )

        if supplier.business_id != branch.business_id:
            raise serializers.ValidationError(
                'Supplier and branch must belong to the same business.'
            )

        product_ids = [item['product'].id for item in items]
        if not items:
            raise serializers.ValidationError(
                'A purchase order needs at least one item.'
            )
        if len(product_ids) != len(set(product_ids)):
            raise serializers.ValidationError(
                'Each product can appear only once per purchase order.'
            )

        for item in items:
            if item['product'].business_id != branch.business_id:
                raise serializers.ValidationError(
                    'All products must belong to the branch business.'
                )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop('items')
        branch = validated_data['branch']
        user = self.context['request'].user

        total = sum(
            item['unit_cost'] * item['quantity'] for item in items
        )

        order = PurchaseOrder.objects.create(
            business=branch.business,
            branch=branch,
            created_by=user,
            status='DRAFT',
            total_amount=total,
            **{'supplier': validated_data['supplier']}
        )

        for item in items:
            PurchaseOrderItem.objects.create(
                purchase_order=order,
                product=item['product'],
                quantity=item['quantity'],
                unit_cost=item['unit_cost'],
                line_total=item['unit_cost'] * item['quantity']
            )

        create_audit_log(
            business=order.business,
            user=user,
            action='CREATE',
            model_name='PurchaseOrder',
            object_id=order.id,
            description=f'Purchase order #{order.id} created.'
        )
        from .approvals import request_approval
        request_approval(order, user)
        return order


class GoodsReceiptItemInputSerializer(serializers.Serializer):
    purchase_order_item = serializers.PrimaryKeyRelatedField(
        queryset=PurchaseOrderItem.objects.all()
    )
    quantity_received = serializers.IntegerField(min_value=1)


class GoodsReceiptSerializer(serializers.ModelSerializer):
    items = serializers.SerializerMethodField()

    class Meta:
        model = GoodsReceipt
        fields = '__all__'

    def get_items(self, obj):
        return [
            {
                'product': item.purchase_order_item.product.name,
                'quantity_received': item.quantity_received
            }
            for item in obj.items.select_related(
                'purchase_order_item__product'
            )
        ]


class GoodsReceiptCreateSerializer(serializers.Serializer):
    purchase_order = serializers.PrimaryKeyRelatedField(
        queryset=PurchaseOrder.objects.all()
    )
    reference = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    payment_method = serializers.ChoiceField(choices=['CASH', 'UPI', 'CARD', 'BANK', 'UNSPEC'], write_only=True)
    items = GoodsReceiptItemInputSerializer(many=True)

    def validate(self, attrs):
        order = attrs['purchase_order']
        user = self.context['request'].user

        if not can_manage_procurement(user, order.branch):
            raise serializers.ValidationError(
                'Only business owners and assigned branch managers '
                'can receive goods.'
            )
        if order.status == 'DRAFT':
            raise serializers.ValidationError('Mark this draft as ordered before receiving goods.')
        if order.status not in ['ORDERED', 'PARTIAL']:
            raise serializers.ValidationError('This order is complete or cancelled. Choose an open order.')

        if not attrs['items']:
            raise serializers.ValidationError(
                'Add at least one received item.'
            )

        item_ids = [
            item['purchase_order_item'].id for item in attrs['items']
        ]
        if len(item_ids) != len(set(item_ids)):
            raise serializers.ValidationError(
                'Do not repeat a purchase order item.'
            )

        for item in attrs['items']:
            po_item = item['purchase_order_item']
            if po_item.purchase_order_id != order.id:
                raise serializers.ValidationError(
                    'An item does not belong to this purchase order.'
                )
            if (
                po_item.received_quantity + item['quantity_received']
                > po_item.quantity
            ):
                raise serializers.ValidationError(
                    f'Received quantity exceeds ordered quantity for '
                    f'{po_item.product.name}.'
                )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        order = PurchaseOrder.objects.select_for_update().get(
            pk=validated_data['purchase_order'].pk
        )
        user = self.context['request'].user
        receipt_items = validated_data['items']

        if order.status not in ['ORDERED', 'PARTIAL']:
            raise serializers.ValidationError('This order is already complete or cancelled. Refresh the order list.')
        receipt = GoodsReceipt.objects.create(
            purchase_order=order,
            received_by=user,
            reference=validated_data.get('reference', ''),
            notes=validated_data.get('notes', '')
        )

        received_cost = Decimal('0.00')
        for item in receipt_items:
            po_item = PurchaseOrderItem.objects.select_for_update().get(
                pk=item['purchase_order_item'].pk
            )
            quantity = item['quantity_received']
            received_cost += po_item.unit_cost * quantity

            if po_item.received_quantity + quantity > po_item.quantity:
                raise serializers.ValidationError(
                    f'Received quantity exceeds ordered quantity for '
                    f'{po_item.product.name}.'
                )

            inventory, _ = Inventory.objects.get_or_create(
                branch=order.branch,
                product=po_item.product,
                defaults={'quantity': 0}
            )
            inventory = Inventory.objects.select_for_update().get(
                pk=inventory.pk
            )
            inventory.quantity += quantity
            inventory.save(update_fields=['quantity', 'updated_at'])

            po_item.received_quantity += quantity
            po_item.save(update_fields=['received_quantity'])

            GoodsReceiptItem.objects.create(
                goods_receipt=receipt,
                purchase_order_item=po_item,
                quantity_received=quantity
            )

            StockMovement.objects.create(
                inventory=inventory,
                movement_type='IN',
                quantity=quantity,
                reference=f'GR-{receipt.id}',
                notes=f'Goods received against PO-{order.id}'
            )

        order_items = list(order.items.all())
        if all(i.received_quantity == i.quantity for i in order_items):
            order.status = 'RECEIVED'
        else:
            order.status = 'PARTIAL'

        order.save(update_fields=['status'])

        from apps.finance.services import record_receipt_expense
        expense = record_receipt_expense(receipt, received_cost, user, validated_data['payment_method'])
        create_audit_log(order.business, user, 'CREATE', 'Expense', expense.pk,
                         f'Inventory purchase expense recorded for goods receipt #{receipt.pk}.')

        create_audit_log(
            business=order.business,
            user=user,
            action='CREATE',
            model_name='GoodsReceipt',
            object_id=receipt.id,
            description=(
                f'Goods receipt #{receipt.id} recorded '
                f'for purchase order #{order.id}.'
            )
        )

        return receipt
