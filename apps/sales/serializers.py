
from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from apps.audit_logs.services import create_audit_log
from apps.branches.models import Branch, BranchAssignment
from apps.businesses.models import BusinessMember
from apps.inventory.models import Product, Inventory, StockMovement

from .models import Customer, Sale, SaleItem
from django.db import transaction
from apps.notifications.tasks import generate_low_stock_notification


def get_accessible_branches(user):
    from apps.businesses.access import accessible_branches
    return accessible_branches(user)


def models_q(owner_businesses, assigned):
    from django.db.models import Q
    return Q(business_id__in=owner_businesses) | Q(id__in=assigned)


class SaleItemInputSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True)
    )
    quantity = serializers.IntegerField(min_value=1)


class SaleItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='product.name', read_only=True
    )

    class Meta:
        model = SaleItem
        fields = [
            'id', 'product', 'product_name',
            'quantity', 'unit_price', 'line_total'
        ]


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class SaleSerializer(serializers.ModelSerializer):
    items = SaleItemSerializer(many=True, read_only=True)

    class Meta:
        model = Sale
        fields = '__all__'


class SaleCreateSerializer(serializers.ModelSerializer):
    items = SaleItemInputSerializer(many=True)
    branch = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.all(), required=False
    )
    discount_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100, default=0)
    points_redeemed = serializers.IntegerField(min_value=0, default=0)
    customer = serializers.PrimaryKeyRelatedField(
        queryset=Customer.objects.all(),
        required=False,
        allow_null=True
    )

    class Meta:
        model = Sale
        fields = ['branch', 'customer', 'items', 'discount_percent', 'points_redeemed']

    def validate(self, attrs):
        from apps.businesses.access import primary_membership
        from apps.branches.services import employee_billing_branch
        user = self.context['request'].user
        assigned = employee_billing_branch(user)
        if not assigned:
            raise serializers.ValidationError('Billing requires an employee account with an assigned branch.')
        if attrs.get('branch') and attrs['branch'].pk != assigned.pk:
            raise serializers.ValidationError('You can only bill for your assigned branch.')
        attrs['branch'] = assigned
        branch = assigned
        customer = attrs.get('customer')
        items = attrs['items']
        user = self.context['request'].user

        if not get_accessible_branches(user).filter(id=branch.id).exists():
            raise serializers.ValidationError(
                'You do not have access to this branch.'
            )

        if customer and customer.business_id != branch.business_id:
            raise serializers.ValidationError(
                'Customer belongs to another business.'
            )

        product_ids = [item['product'].id for item in items]
        if len(product_ids) != len(set(product_ids)):
            raise serializers.ValidationError(
                'Do not include the same product more than once.'
            )

        for item in items:
            if item['product'].business_id != branch.business_id:
                raise serializers.ValidationError(
                    'A product belongs to another business.'
                )

        if not items:
            raise serializers.ValidationError(
                'A sale must contain at least one item.'
            )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop('items')
        branch = validated_data['branch']
        user = self.context['request'].user

        subtotal = Decimal('0.00')
        locked_items = []

        # Lock stock rows to prevent simultaneous sales overselling stock.
        for item in items:
            product = item['product']
            quantity = item['quantity']

            try:
                inventory = Inventory.objects.select_for_update().get(
                    branch=branch,
                    product=product
                )
            except Inventory.DoesNotExist:
                raise serializers.ValidationError(
                    f'No inventory record for {product.name}.'
                )

            if inventory.quantity < quantity:
                raise serializers.ValidationError(
                    f'Insufficient stock for {product.name}. '
                    f'Available: {inventory.quantity}.'
                )

            price = product.selling_price
            subtotal += price * quantity
            locked_items.append((inventory, product, quantity, price))

        from apps.sales.loyalty import calculate_bill
        customer = validated_data.get('customer')
        if customer:
            customer = Customer.objects.select_for_update().get(pk=customer.pk)
        points = validated_data.get('points_redeemed', 0)
        if points and (not customer or customer.loyalty_points < points):
            raise serializers.ValidationError('Customer has insufficient loyalty points.')
        try:
            discount, redemption, tax, earned, total = calculate_bill(
                subtotal, validated_data.get('discount_percent', Decimal('0')), points, branch.business)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))
        if not customer:
            earned = 0
        sale = Sale.objects.create(
            created_by=user, subtotal=subtotal, total_amount=total, tax_amount=tax,
            discount_amount=discount, loyalty_discount=redemption,
            tax_rate=branch.business.tax_rate, points_earned=earned, **validated_data
        )
        if customer:
            customer.loyalty_points = customer.loyalty_points - points + earned
            customer.save(update_fields=['loyalty_points'])

        for inventory, product, quantity, price in locked_items:
            SaleItem.objects.create(
                sale=sale,
                product=product,
                quantity=quantity,
                unit_price=price,
                line_total=price * quantity
            )

            inventory.quantity -= quantity
            inventory.save(update_fields=['quantity', 'updated_at'])

            transaction.on_commit(
                lambda inventory_id=inventory.id:
                    generate_low_stock_notification.delay(inventory_id),
                robust=True
            )
            StockMovement.objects.create(
                inventory=inventory,
                movement_type='OUT',
                quantity=quantity,
                reference=f'SALE-{sale.id}',
                notes=f'Sale #{sale.id}'
            )


        create_audit_log(
            business=branch.business,
            user=user,
            action='CREATE',
            model_name='Sale',
            object_id=sale.id,
            description=f'Sale #{sale.id} created. Total: {sale.total_amount}'
        )
        return sale
