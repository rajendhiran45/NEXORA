from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch, BranchAssignment
from apps.branches.services import assign_manager, assign_employee
from apps.inventory.models import Product, Inventory, StockMovement
from apps.sales.models import Customer, Sale, SaleItem
from apps.finance.models import Expense, ExpenseCategory
from apps.procurement.models import Supplier, PurchaseOrder, PurchaseOrderItem


class Command(BaseCommand):
    help = 'Create an isolated NEXORA demonstration business with sample records.'

    @transaction.atomic
    def handle(self, *args, **options):
        email = 'nexora-demo@example.com'
        User = get_user_model()
        usernames = ['nexora_demo_owner', 'nexora_demo_manager', 'nexora_demo_employee']
        if Business.objects.filter(email__iexact=email).exists():
            self.stdout.write('Demo business already exists; no records changed.')
            return
        if User.objects.filter(username__in=usernames).exists():
            raise CommandError('Demo usernames already exist. No records changed.')
        business = Business.objects.create(name='NEXORA Demo Retail', email=email, city='Chennai')
        users = []
        for username, role in zip(usernames, ['OWNER', 'MANAGER', 'EMPLOYEE']):
            user = User(username=username, email=username + '@example.com')
            user.set_unusable_password()
            user.save()
            member = BusinessMember.objects.create(user=user, business=business, role=role)
            users.append((user, member))
        branches = [Branch.objects.create(business=business, name=name, city='Chennai')
                    for name in ['Main Store', 'City Store']]
        assign_manager(branches[0].pk, users[1][1].pk)
        assign_employee(branches[0].pk, users[2][1].pk)
        products = [Product.objects.create(business=business, name=name, sku=sku,
                                           cost_price=Decimal(cost), selling_price=Decimal(price))
                    for name, sku, cost, price in [
                        ('Rice 5 kg', 'DEMO-RICE', '220', '280'),
                        ('Cooking Oil 1 L', 'DEMO-OIL', '95', '125'),
                        ('Tea 250 g', 'DEMO-TEA', '75', '105')]]
        stocks = {}
        for branch in branches:
            for product in products:
                stock = Inventory.objects.create(branch=branch, product=product, quantity=300, reorder_level=15)
                StockMovement.objects.create(inventory=stock, movement_type='IN', quantity=300, reference='DEMO-OPENING')
                stocks[branch.pk, product.pk] = stock
        customers = [Customer.objects.create(business=business, name=name)
                     for name in ['Walk-in customer', 'Sample customer']]
        now = timezone.now()
        for day in range(45):
            branch = branches[day % 2]
            product = products[day % len(products)]
            quantity = 1 + day % 3
            amount = product.selling_price * quantity
            sale = Sale.objects.create(branch=branch, customer=customers[day % 2], created_by=users[2][0] if branch == branches[0] else users[0][0],
                                       subtotal=amount, total_amount=amount)
            Sale.objects.filter(pk=sale.pk).update(created_at=now - timedelta(days=day))
            SaleItem.objects.create(sale=sale, product=product, quantity=quantity,
                                    unit_price=product.selling_price, line_total=amount)
            stock = stocks[branch.pk, product.pk]
            stock.quantity -= quantity
            stock.save(update_fields=['quantity', 'updated_at'])
            StockMovement.objects.create(inventory=stock, movement_type='OUT', quantity=quantity, reference=f'DEMO-SALE-{sale.pk}')
        category = ExpenseCategory.objects.create(business=business, name='Utilities')
        for branch in branches:
            Expense.objects.create(branch=branch, category=category, recorded_by=users[0][0],
                                   description='Sample electricity expense', amount=Decimal('850'),
                                   payment_method='BANK', expense_date=timezone.localdate())
        supplier = Supplier.objects.create(business=business, name='Sample Wholesale Supply')
        order = PurchaseOrder.objects.create(business=business, branch=branches[0], supplier=supplier,
                                             created_by=users[0][0], status='DRAFT', total_amount=Decimal('2200'))
        PurchaseOrderItem.objects.create(purchase_order=order, product=products[0], quantity=10,
                                         unit_cost=Decimal('220'), line_total=Decimal('2200'))
        self.stdout.write(self.style.SUCCESS('Created NEXORA Demo Retail with two branches, 45 invoices and sample stock, expenses and purchasing. Demo accounts have unusable passwords.'))
