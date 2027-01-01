from django.db import models
from django.conf import settings
from django.db import models


class ExpenseCategory(models.Model):
    business = models.ForeignKey(
        'businesses.Business',
        on_delete=models.PROTECT,
        related_name='expense_categories'
    )
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['business', 'name'],
                name='unique_expense_category_per_business'
            )
        ]

    def __str__(self):
        return self.name


class Expense(models.Model):
    PAYMENT_METHODS = [
        ('CASH', 'Cash'),
        ('UPI', 'UPI'),
        ('CARD', 'Card'),
        ('BANK', 'Bank Transfer'),
        ('UNSPEC', 'Not specified'),
    ]

    goods_receipt = models.OneToOneField(
        'procurement.GoodsReceipt', on_delete=models.PROTECT, null=True, blank=True,
        related_name='purchase_expense'
    )

    branch = models.ForeignKey(
        'branches.Branch',
        on_delete=models.PROTECT,
        related_name='expenses'
    )
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.PROTECT,
        related_name='expenses'
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT
    )
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(
        max_length=10, choices=PAYMENT_METHODS
    )
    expense_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.description} - {self.amount}'
