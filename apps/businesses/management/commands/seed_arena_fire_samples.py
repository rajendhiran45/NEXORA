import os
import secrets
import tempfile
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.audit_logs.services import create_audit_log
from apps.branches.models import Branch
from apps.branches.services import assign_employee, assign_manager
from apps.businesses.models import Business, BusinessMember
from apps.inventory.models import Inventory, Product, StockMovement
from apps.procurement.models import Supplier, PurchaseOrder, PurchaseOrderItem
from apps.sales.models import Customer


PRODUCTS = [
    ('ABC Fire Extinguisher 4 kg', 'ABC4', 1150, 1650),
    ('ABC Fire Extinguisher 6 kg', 'ABC6', 1550, 2250),
    ('ABC Fire Extinguisher 9 kg', 'ABC9', 2350, 3200),
    ('CO2 Fire Extinguisher 2 kg', 'CO2-2', 1750, 2500),
    ('CO2 Fire Extinguisher 4.5 kg', 'CO2-45', 3250, 4450),
    ('Optical Smoke Detector', 'SMOKE', 480, 725),
    ('Fixed Temperature Heat Detector', 'HEAT', 520, 790),
    ('Manual Fire Alarm Call Point', 'MCP', 410, 650),
    ('Fire Alarm Sounder', 'SOUNDER', 560, 840),
    ('LED Emergency Exit Sign', 'EXIT', 690, 990),
    ('Fire Blanket 1.2 m', 'BLANKET', 620, 890),
    ('Fire Extinguisher Cabinet', 'CABINET', 980, 1450),
    ('Fire Hose Reel Cabinet', 'HOSE-REEL', 2950, 4250),
]

LOCATIONS = [
    ('Karur Service Depot (Sample)', 'Karur', [
        ('raj.kumar.aft.sample', 'Raj', 'Kumar', 'MANAGER'),
        ('ritika.sharma.aft.sample', 'Ritika', 'Sharma', 'EMPLOYEE'),
        ('suresh.babu.aft.sample', 'Suresh', 'Babu', 'EMPLOYEE')]),
    ('Tiruchirappalli Sales Office (Sample)', 'Tiruchirappalli', [
        ('karthik.rajan.aft.sample', 'Karthik', 'Rajan', 'MANAGER'),
        ('divya.ravi.aft.sample', 'Divya', 'Ravi', 'EMPLOYEE'),
        ('vijay.nathan.aft.sample', 'Vijay', 'Nathan', 'EMPLOYEE')]),
    ('Musiri Distribution Point (Sample)', 'Musiri', [
        ('meena.selvan.aft.sample', 'Meena', 'Selvan', 'MANAGER'),
        ('aravind.kumar.aft.sample', 'Aravind', 'Kumar', 'EMPLOYEE'),
        ('priya.mohan.aft.sample', 'Priya', 'Mohan', 'EMPLOYEE')]),
]


class Command(BaseCommand):
    help = 'Add isolated, labeled inventory and team samples to Arena Fire Tamil.'

    def add_arguments(self, parser):
        parser.add_argument('--credentials-dir', required=True, help='Private local directory for new account credentials.')

    def handle(self, *args, **options):
        directory = Path(options['credentials_dir']).resolve()
        if not directory.is_dir():
            raise CommandError('Credentials directory does not exist.')
        credential_path = None
        try:
            with transaction.atomic():
                matches = list(Business.objects.select_for_update().filter(name__iexact='Arena Fire Tamil')[:2])
                if len(matches) != 1:
                    raise CommandError('Expected exactly one Arena Fire Tamil business.')
                business = matches[0]
                User = get_user_model()
                credentials = []
                branches = []
                for name, city, people in LOCATIONS:
                    branch, _ = Branch.objects.get_or_create(business=business, name=name, defaults={'city': city})
                    branches.append(branch)
                    for username, first, last, role in people:
                        user = User.objects.filter(username=username).first()
                        if user:
                            member = BusinessMember.objects.filter(user=user, business=business, role=role).first()
                            if not member or user.is_staff or user.is_superuser:
                                raise CommandError('A sample username is already in use.')
                            continue
                        password = secrets.token_urlsafe(18)
                        user = User.objects.create_user(username=username, password=password, first_name=first,
                                                        last_name=last, email=username + '@example.com')
                        member = BusinessMember.objects.create(user=user, business=business, role=role)
                        if role == 'MANAGER':
                            assign_manager(branch.pk, member.pk)
                        else:
                            assign_employee(branch.pk, member.pk)
                        credentials.append(f'{role} | {first} {last} | {branch.name} | {username} | {password}')
                        create_audit_log(business, None, 'CREATE', 'BusinessMember', member.pk,
                                         'Sample team account created by seed command.')
                # Include the existing HQ without changing its manager or employee assignments.
                all_branches = list(business.branches.filter(is_active=True, name__in=['HQ'] + [x[0] for x in LOCATIONS]))
                products = []
                for name, sku, cost, price in PRODUCTS:
                    product, created = Product.objects.get_or_create(
                        business=business, sku='AFT-SAMPLE-' + sku,
                        defaults={'name': name, 'cost_price': Decimal(cost), 'selling_price': Decimal(price),
                                  'description': 'Illustrative sample inventory record.'})
                    products.append(product)
                    if created:
                        create_audit_log(business, None, 'CREATE', 'Product', product.pk, 'Sample product created.')
                    for index, branch in enumerate(all_branches):
                        quantity = 3 if sku == 'MCP' and index == 0 else 12 + ((index + len(sku)) % 9)
                        stock, new = Inventory.objects.get_or_create(branch=branch, product=product,
                            defaults={'quantity': quantity, 'reorder_level': 5})
                        if new:
                            StockMovement.objects.create(inventory=stock, movement_type='IN', quantity=quantity,
                                                         reference='AFT-SAMPLE-OPENING')
                            create_audit_log(business, None, 'CREATE', 'Inventory', stock.pk, 'Sample opening stock created.')
                supplier, _ = Supplier.objects.get_or_create(business=business, name='Sample Safety Supply Co.',
                                                              defaults={'email': 'safety-supply@example.com'})
                Customer.objects.get_or_create(business=business, phone='0000000042',
                    defaults={'name': 'Sample Facilities Customer', 'loyalty_points': 25})
                if all_branches and products and not PurchaseOrder.objects.filter(
                        business=business, supplier=supplier, status='DRAFT').exists():
                    product = products[0]
                    order = PurchaseOrder.objects.create(business=business, branch=branches[0], supplier=supplier,
                        created_by=business.members.get(role='OWNER', is_active=True).user,
                        status='DRAFT', total_amount=product.cost_price * 5)
                    PurchaseOrderItem.objects.create(purchase_order=order, product=product, quantity=5,
                        unit_cost=product.cost_price, line_total=product.cost_price * 5)
                    create_audit_log(business, None, 'CREATE', 'PurchaseOrder', order.pk, 'Sample draft order created.')
                if credentials:
                    fd, credential_path = tempfile.mkstemp(prefix='.nexora-sample-credentials-', suffix='.txt',
                                                           dir=directory, text=True)
                    with os.fdopen(fd, 'w') as stream:
                        stream.write('Arena Fire Tamil sample accounts\nKeep this file private.\n\n' + '\n'.join(credentials) + '\n')
            self.stdout.write(f'Processed {len(products)} sample products across {len(all_branches)} branches; '
                              f'created {len(credentials)} accounts.')
            if credential_path:
                self.stdout.write('Private credentials file: ' + credential_path)
        except Exception:
            if credential_path and os.path.exists(credential_path):
                os.unlink(credential_path)
            raise
