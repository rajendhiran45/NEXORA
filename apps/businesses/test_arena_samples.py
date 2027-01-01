import io
import os
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.branches.models import Branch
from apps.businesses.models import Business, BusinessMember
from apps.inventory.models import Product, Inventory, StockMovement
from apps.procurement.models import PurchaseOrder


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ArenaSamplesTests(TestCase):
    def test_seed_is_scoped_and_idempotent(self):
        business = Business.objects.create(name='Arena Fire Tamil', email='arena@example.com', city='Kulithalai')
        other = Business.objects.create(name='Other', email='other@example.com', city='City')
        owner = get_user_model().objects.create_user(username='owner')
        BusinessMember.objects.create(business=business, user=owner, role='OWNER')
        Branch.objects.create(business=business, name='HQ', city='Kulithalai')
        with tempfile.TemporaryDirectory() as directory:
            call_command('seed_arena_fire_samples', credentials_dir=directory, stdout=io.StringIO())
            files = list(Path(directory).iterdir())
            self.assertEqual(len(files), 1)
            self.assertEqual(os.stat(files[0]).st_mode & 0o777, 0o600)
            call_command('seed_arena_fire_samples', credentials_dir=directory, stdout=io.StringIO())
            self.assertEqual(len(list(Path(directory).iterdir())), 1)
        self.assertEqual(business.branches.count(), 4)
        self.assertEqual(business.products.count(), 13)
        self.assertEqual(Inventory.objects.filter(branch__business=business).count(), 52)
        self.assertEqual(StockMovement.objects.filter(inventory__branch__business=business).count(), 52)
        self.assertEqual(business.members.count(), 10)
        self.assertEqual(PurchaseOrder.objects.filter(business=business, status='DRAFT').count(), 1)
        self.assertFalse(other.products.exists())
