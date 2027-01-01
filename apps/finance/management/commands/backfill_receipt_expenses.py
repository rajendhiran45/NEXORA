from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.procurement.models import GoodsReceipt
from apps.finance.models import Expense
from apps.finance.services import record_receipt_expense
from apps.audit_logs.services import create_audit_log


class Command(BaseCommand):
    help = 'Link historical goods receipts to inventory purchase expenses. Preview unless --apply is supplied.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        count = 0
        for receipt in GoodsReceipt.objects.select_related('purchase_order__business', 'purchase_order__branch', 'received_by').prefetch_related('items__purchase_order_item'):
            if Expense.objects.filter(goods_receipt=receipt).exists():
                continue
            amount = sum((item.quantity_received * item.purchase_order_item.unit_cost for item in receipt.items.all()), Decimal('0'))
            if amount <= 0:
                continue
            # Avoid duplicating a manually entered expense explicitly referencing this receipt.
            if Expense.objects.filter(branch=receipt.purchase_order.branch, description__icontains=f'GR #{receipt.pk}').exists():
                self.stdout.write(f'Skipping receipt #{receipt.pk}: possible existing manual expense.')
                continue
            count += 1
            if options['apply']:
                with transaction.atomic():
                    expense = record_receipt_expense(receipt, amount, receipt.received_by, 'UNSPEC')
                    create_audit_log(receipt.purchase_order.business, None, 'CREATE', 'Expense', expense.pk,
                                     f'Historical inventory purchase expense linked to GR #{receipt.pk}.')
            self.stdout.write(f'GR #{receipt.pk}: {amount} (payment not specified)')
        self.stdout.write(f'{count} receipt expenses ' + ('processed.' if options['apply'] else 'would be created. Use --apply to create them.'))
