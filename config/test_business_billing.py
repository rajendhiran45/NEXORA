from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch, BranchAssignment
from apps.inventory.models import Product, Inventory, StockMovement
from apps.sales.models import Sale


class BusinessBillingTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username='owner')
        self.dev = get_user_model().objects.create_superuser(username='dev', password='unused')
        self.a = Business.objects.create(name='A', email='a@example.com', city='City')
        self.b = Business.objects.create(name='B', email='b@example.com', city='City')
        BusinessMember.objects.create(user=self.owner, business=self.a, role='OWNER')
        self.branch = Branch.objects.create(business=self.a, name='Main', city='City')
        self.other = Branch.objects.create(business=self.b, name='Other', city='City')
        self.product = Product.objects.create(business=self.a, name='Rice', sku='R1',
                                              cost_price=10, selling_price=20)
        self.employee = get_user_model().objects.create_user(username='employee')
        member = BusinessMember.objects.create(user=self.employee, business=self.a, role='EMPLOYEE')
        BranchAssignment.objects.create(member=member, branch=self.branch)
        self.stock = Inventory.objects.create(branch=self.branch, product=self.product, quantity=8)

    def test_owner_cannot_access_directory_or_other_business(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get('/workspace/business-directory/').status_code, 403)
        self.assertEqual(self.client.get(f'/workspace/business/{self.b.pk}/').status_code, 404)
        self.assertNotContains(self.client.get('/workspace/business/'), 'Other')

    def test_developer_directory_contains_both(self):
        self.client.force_login(self.dev)
        response = self.client.get('/workspace/business-directory/')
        self.assertNotContains(response, 'Create a business')
        self.assertEqual(self.client.post('/workspace/business-directory/', {}).status_code, 405)
        self.assertContains(response, 'Manage business', count=2)

    def test_billing_deducts_stock_and_prints_invoice(self):
        self.client.force_login(self.employee)
        response = self.client.post('/workspace/billing/', {
            'branch': self.branch.pk, 'product': [self.product.pk], 'quantity': [3],
            'tax_amount': '0', 'discount_amount': '0',
        })
        sale = Sale.objects.get()
        self.assertRedirects(response, f'/workspace/billing/{sale.pk}/')
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 5)
        self.assertEqual(sale.total_amount, 60)
        self.assertTrue(StockMovement.objects.filter(inventory=self.stock, movement_type='OUT').exists())
        self.assertContains(self.client.get(f'/workspace/billing/{sale.pk}/'), 'Print invoice')

    def test_employee_cannot_bill_other_branch(self):
        self.client.force_login(self.employee)
        response = self.client.post('/workspace/billing/', {
            'branch': self.other.pk, 'product': [self.product.pk], 'quantity': [1]
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Sale.objects.exists())

    def test_legacy_multiple_memberships_do_not_expose_other_business(self):
        BusinessMember.objects.create(user=self.owner, business=self.b, role='OWNER')
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(f'/workspace/business/{self.b.pk}/').status_code, 404)
