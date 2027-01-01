from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch, BranchAssignment
from apps.inventory.models import Product, Inventory
from apps.sales.models import Customer, Sale
from apps.audit_logs.models import AuditLog


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class BillingLoyaltyTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username='owner')
        self.employee = User.objects.create_user(username='employee')
        self.manager = User.objects.create_user(username='manager')
        self.business = Business.objects.create(name='Shop', email='shop@example.com', city='City', tax_rate=Decimal('5'))
        self.branch = Branch.objects.create(business=self.business, name='Main', city='City')
        self.other = Branch.objects.create(business=self.business, name='Other', city='City')
        for user, role in [(self.owner, 'OWNER'), (self.employee, 'EMPLOYEE'), (self.manager, 'MANAGER')]:
            member = BusinessMember.objects.create(user=user, business=self.business, role=role)
            if role == 'EMPLOYEE':
                BranchAssignment.objects.create(member=member, branch=self.branch)
            if role == 'MANAGER':
                self.branch.manager = member
                self.branch.save()
        self.product = Product.objects.create(business=self.business, name='Rice', sku='R', cost_price=50, selling_price=100)
        self.stock = Inventory.objects.create(branch=self.branch, product=self.product, quantity=10)
        self.customer = Customer.objects.create(business=self.business, name='Test Customer', phone='0000000001', loyalty_points=30)

    def test_employee_billing_calculates_and_audits(self):
        self.client.force_login(self.employee)
        page = self.client.get('/workspace/billing/')
        self.assertContains(page, 'Main')
        self.assertNotContains(page, 'name="branch"')
        self.assertNotContains(page, 'Other')
        response = self.client.post('/workspace/billing/', {
            'product': [self.product.pk], 'quantity': [2], 'customer': self.customer.pk,
            'discount_percent': '10', 'points_redeemed': '20', 'tax_amount': '9999'
        })
        self.assertEqual(response.status_code, 302)
        sale = Sale.objects.get()
        self.assertEqual(sale.branch, self.branch)
        self.assertEqual(sale.discount_amount, Decimal('20'))
        self.assertEqual(sale.loyalty_discount, Decimal('20'))
        self.assertEqual(sale.tax_amount, Decimal('8'))
        self.assertEqual(sale.total_amount, Decimal('168'))
        self.customer.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(self.customer.loyalty_points, 11)
        self.assertEqual(self.stock.quantity, 8)
        self.assertTrue(AuditLog.objects.filter(user=self.employee, model_name='Request', description__contains='POST /workspace/billing/').exists())

    def test_rejects_excess_points_and_other_branch(self):
        self.client.force_login(self.employee)
        response = self.client.post('/workspace/billing/', {
            'product': [self.product.pk], 'quantity': [1], 'customer': self.customer.pk, 'points_redeemed': 31
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Sale.objects.exists())
        response = self.client.post('/api/sales/', {
            'branch': self.other.pk, 'items': [{'product': self.product.pk, 'quantity': 1}]
        }, content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Sale.objects.exists())

    def test_only_employees_can_bill_and_owners_control_details(self):
        for user in [self.owner, self.manager]:
            self.client.force_login(user)
            self.assertEqual(self.client.get('/workspace/billing/').status_code, 403)
        self.assertEqual(self.client.post('/workspace/business/', {'action': 'details'}).status_code, 403)
        self.assertEqual(self.client.post('/workspace/business/', {'action': 'password'}).status_code, 403)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get('/workspace/business/'), 'Company details and billing settings')
        self.assertEqual(self.client.post('/workspace/business/', {
            'action': 'details', 'name': 'Updated', 'email': 'shop@example.com', 'city': 'City',
            'tax_rate': '18', 'loyalty_earn_step': '100', 'loyalty_point_value': '1'
        }).status_code, 302)
        self.business.refresh_from_db()
        self.assertEqual(self.business.tax_rate, Decimal('18'))

    def test_add_customer_and_reset_team_password(self):
        self.client.force_login(self.employee)
        response = self.client.post('/workspace/billing/customers/', {'name': 'New Customer', 'phone': '00000 00002'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Customer.objects.filter(business=self.business, phone='0000000002').exists())
        self.assertEqual(self.client.get('/workspace/my-branch/').status_code, 200)
        self.client.force_login(self.owner)
        member = BusinessMember.objects.get(user=self.employee)
        response = self.client.post('/workspace/business/', {'action': 'password', 'member': member.pk, 'password': 'NewSafePassword879!'})
        self.assertEqual(response.status_code, 302)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password('NewSafePassword879!'))
        self.assertFalse(AuditLog.objects.filter(description__contains='NewSafePassword879!').exists())

    def test_registration_is_only_company_creation_route(self):
        dev = get_user_model().objects.create_superuser(username='dev', password='DevPass879!')
        self.client.force_login(dev)
        self.assertEqual(self.client.post('/workspace/business-directory/', {}).status_code, 405)
