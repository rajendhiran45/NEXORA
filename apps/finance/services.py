from decimal import Decimal
from django.utils import timezone
from apps.finance.models import Expense, ExpenseCategory


def record_receipt_expense(receipt, amount, user, payment_method):
    order = receipt.purchase_order
    category, _ = ExpenseCategory.objects.get_or_create(business=order.business, name='Inventory purchases')
    expense, _ = Expense.objects.get_or_create(
        goods_receipt=receipt,
        defaults={
            'branch': order.branch, 'category': category, 'recorded_by': user,
            'description': f'Inventory purchase · PO #{order.pk} · GR #{receipt.pk}',
            'amount': Decimal(amount), 'payment_method': payment_method,
            'expense_date': timezone.localdate(receipt.received_at),
        }
    )
    return expense
