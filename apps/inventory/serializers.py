
from rest_framework import serializers
from .models import Product, Inventory, StockMovement


class ProductSerializer(serializers.ModelSerializer):
    def validate_barcode(self, value):
        return value.strip() or None if value else None

    class Meta:
        model = Product
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class InventorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='product.name', read_only=True
    )
    branch_name = serializers.CharField(
        source='branch.name', read_only=True
    )

    class Meta:
        model = Inventory
        fields = '__all__'
        read_only_fields = ['id', 'updated_at']


class StockMovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockMovement
        fields = '__all__'
        read_only_fields = ['id', 'created_at']
