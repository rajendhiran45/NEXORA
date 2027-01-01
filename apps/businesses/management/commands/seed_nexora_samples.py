from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch
from apps.branches.services import assign_manager, assign_employee
from apps.inventory.models import Product, Inventory, StockMovement


class Command(BaseCommand):
    help = 'Create two isolated sample businesses with branches and team members.'

    @transaction.atomic
    def handle(self, *args, **options):
        call_command('seed_nexora_demo', stdout=self.stdout)
        email = 'sample-stationery@example.com'
        if Business.objects.filter(email__iexact=email).exists():
            self.stdout.write('Sample Stationery already exists; no changes made to it.')
            return
        User = get_user_model()
        names = ['sample_stationery_owner', 'sample_stationery_manager', 'sample_stationery_employee']
        if User.objects.filter(username__in=names).exists():
            raise CommandError('Sample usernames already exist.')
        business = Business.objects.create(name='Sample Stationery', email=email, city='Coimbatore')
        members = []
        for name, role in zip(names, ['OWNER', 'MANAGER', 'EMPLOYEE']):
            user = User(username=name, email=name + '@example.com')
            user.set_unusable_password()
            user.save()
            members.append(BusinessMember.objects.create(user=user, business=business, role=role))
        branches = [Branch.objects.create(business=business, name=name, city='Coimbatore')
                    for name in ['Central Shop', 'West Shop']]
        assign_manager(branches[0].pk, members[1].pk)
        assign_employee(branches[0].pk, members[2].pk)
        for name, sku, cost, price in [('Notebook', 'SAMPLE-NOTE', 30, 45), ('Pen Set', 'SAMPLE-PEN', 20, 35)]:
            product = Product.objects.create(business=business, name=name, sku=sku,
                                             cost_price=Decimal(cost), selling_price=Decimal(price))
            for branch in branches:
                stock = Inventory.objects.create(branch=branch, product=product, quantity=50, reorder_level=10)
                StockMovement.objects.create(inventory=stock, movement_type='IN', quantity=50, reference='SAMPLE-OPENING')
        self.stdout.write('Created Sample Stationery with two branches and three role accounts.')
