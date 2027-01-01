from django.db import models

# Create your models here.

from django.db import models
from django.core.exceptions import ValidationError

from apps.businesses.models import Business
from apps.branches.models import Branch


class Product(models.Model):
    business = models.ForeignKey(
        Business, on_delete=models.PROTECT, related_name='products'
    )
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=50)
    barcode = models.CharField(max_length=80, null=True, blank=True)
    description = models.TextField(blank=True)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['business', 'sku'],
                name='unique_product_sku_per_business'
            ),
            models.UniqueConstraint(fields=['business', 'barcode'], name='unique_product_barcode_per_business'),
        ]

    def __str__(self):
        return f'{self.name} ({self.sku})'


class Inventory(models.Model):
    branch = models.ForeignKey(
        Branch, on_delete=models.PROTECT, related_name='inventory'
    )
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name='stock_records'
    )
    quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=10)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['branch', 'product'],
                name='unique_product_per_branch'
            )
        ]

    def clean(self):
        if self.branch_id and self.product_id:
            if self.branch.business_id != self.product.business_id:
                raise ValidationError(
                    'Product and branch must belong to the same business.'
                )

    def __str__(self):
        return f'{self.product.name} - {self.branch.name}'


class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ('IN', 'Stock In'),
        ('OUT', 'Stock Out'),
        ('ADJUSTMENT', 'Adjustment'),
    ]

    inventory = models.ForeignKey(
        Inventory, on_delete=models.PROTECT, related_name='movements'
    )
    movement_type = models.CharField(
        max_length=15, choices=MOVEMENT_TYPES
    )
    quantity = models.PositiveIntegerField()
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.inventory.product.name} - {self.movement_type}'
