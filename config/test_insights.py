from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch
from apps.inventory.models import Product
from apps.sales.models import Sale, SaleItem
from apps.finance.models import Expense, ExpenseCategory
from apps.procurement.models import Supplier, PurchaseOrder, PurchaseApproval
from apps.notifications.models import Notification
from config.insights import report_data


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class InsightsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username='owner')
        self.manager = User.objects.create_user(username='manager')
        self.other = User.objects.create_user(username='other')
        self.business = Business.objects.create(name='Shop', email='shop@example.com', city='City')
        BusinessMember.objects.create(user=self.owner, business=self.business, role='OWNER')
        member = BusinessMember.objects.create(user=self.manager, business=self.business, role='MANAGER')
        self.branch = Branch.objects.create(business=self.business, name='Main', city='City', manager=member)
        self.hidden = Branch.objects.create(business=self.business, name='Other', city='City')
        self.product = Product.objects.create(business=self.business, name='Rice', sku='R', cost_price=10, selling_price=20)
        self.supplier = Supplier.objects.create(business=self.business, name='Supplier')

    def test_profit_and_branch_scope(self):
        sale = Sale.objects.create(branch=self.branch, created_by=self.owner, subtotal=40, discount_amount=2, loyalty_discount=1, total_amount=37)
        SaleItem.objects.create(sale=sale, product=self.product, quantity=2, unit_price=20, line_total=40)
        Sale.objects.create(branch=self.hidden, created_by=self.owner, subtotal=500, total_amount=500)
        cat = ExpenseCategory.objects.create(business=self.business, name='Utilities')
        Expense.objects.create(branch=self.branch, category=cat, recorded_by=self.owner, description='Power', amount=5,
                               payment_method='CASH', expense_date=timezone.localdate())
        result = report_data(self.manager, {})
        self.assertEqual(result['totals']['revenue'], 37)
        self.assertEqual(result['totals']['profit'], 12)
        self.assertEqual(len(result['report_rows']), 1)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get('/workspace/profit-analytics/'), 'Estimated profit')
        self.assertContains(self.client.get('/workspace/branch-performance/?start=invalid'), 'valid date range')

    def test_approval_requires_owner_and_records_decision(self):
        self.client.force_login(self.manager)
        response = self.client.post('/api/purchase-orders/', {'branch': self.branch.pk, 'supplier': self.supplier.pk,
            'items': [{'product': self.product.pk, 'quantity': 2, 'unit_cost': '10.00'}]}, content_type='application/json')
        self.assertEqual(response.status_code, 201, response.content)
        order = PurchaseOrder.objects.get()
        approval = PurchaseApproval.objects.get(order=order)
        self.assertEqual(order.status, 'DRAFT')
        self.assertEqual(self.client.post(f'/workspace/approvals/{approval.pk}/decide/', {'decision': 'APPROVED'}).status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(f'/workspace/approvals/{approval.pk}/decide/', {'decision': 'APPROVED'}).status_code, 302)
        order.refresh_from_db(); approval.refresh_from_db()
        self.assertEqual(order.status, 'ORDERED')
        self.assertEqual(approval.status, 'APPROVED')
        self.client.post(f'/workspace/approvals/{approval.pk}/decide/', {'decision': 'REJECTED'})
        order.refresh_from_db()
        self.assertEqual(order.status, 'ORDERED')
        self.assertTrue(Notification.objects.filter(recipient=self.manager).exists())

    def test_notification_is_private_and_marked_read(self):
        n = Notification.objects.create(recipient=self.owner, branch=self.branch, notification_type='SYSTEM', title='Notice', message='Hello')
        self.client.force_login(self.manager)
        self.assertNotContains(self.client.get('/workspace/notifications/'), 'Hello')
        self.assertEqual(self.client.post(f'/workspace/notifications/{n.pk}/read/').status_code, 404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(f'/workspace/notifications/{n.pk}/read/').status_code, 302)
        n.refresh_from_db(); self.assertTrue(n.is_read)
