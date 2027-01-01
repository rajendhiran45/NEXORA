import io
import tempfile
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch
from apps.inventory.models import Product, Inventory
from apps.finance.models import Expense
from apps.procurement.models import Supplier, PurchaseOrder, PurchaseOrderItem, GoodsReceipt
from apps.audit_logs.models import AuditLog


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ReceiptWorkflowTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='owner')
        self.business = Business.objects.create(name='Shop', email='shop@example.com', city='City')
        BusinessMember.objects.create(user=self.user, business=self.business, role='OWNER')
        self.branch = Branch.objects.create(business=self.business, name='Main', city='City')
        self.supplier = Supplier.objects.create(business=self.business, name='Supply')
        self.products = [Product.objects.create(business=self.business, name='Item '+str(i), sku=str(i),
                            cost_price=10, selling_price=20) for i in range(2)]
        self.client.force_authenticate(self.user)

    def test_receipt_multiple_items_and_expenses(self):
        order = PurchaseOrder.objects.create(business=self.business, branch=self.branch, supplier=self.supplier,
                                             created_by=self.user, status='DRAFT', total_amount=40)
        items = [PurchaseOrderItem.objects.create(purchase_order=order, product=p, quantity=2,
                                                  unit_cost=10, line_total=20) for p in self.products]
        payload = {'purchase_order': order.pk, 'payment_method': 'BANK',
                   'items': [{'purchase_order_item': i.pk, 'quantity_received': 1} for i in items]}
        response = self.client.post('/api/goods-receipts/create/', payload, format='json')
        self.assertEqual(response.status_code, 400)
        response = self.client.post(f'/api/purchase-orders/{order.pk}/mark-ordered/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        from apps.procurement.models import PurchaseApproval
        approval = PurchaseApproval.objects.get(order=order)
        self.client.force_authenticate(user=None)
        self.client.force_login(self.user)
        response = self.client.post(f'/workspace/approvals/{approval.pk}/decide/', {'decision': 'APPROVED'})
        self.assertEqual(response.status_code, 302)
        self.client.force_authenticate(self.user)
        response = self.client.post('/api/goods-receipts/create/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        order.refresh_from_db()
        self.assertEqual(order.status, 'PARTIAL')
        self.assertEqual(Expense.objects.get(goods_receipt_id=response.data['id']).amount, 20)
        response = self.client.post('/api/goods-receipts/create/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        order.refresh_from_db()
        self.assertEqual(order.status, 'RECEIVED')
        self.assertEqual(sum(Expense.objects.values_list('amount', flat=True)), 40)
        self.assertEqual(Inventory.objects.filter(branch=self.branch, quantity=2).count(), 2)
        self.assertEqual(self.client.post('/api/goods-receipts/create/', payload, format='json').status_code, 400)
        self.assertEqual(Expense.objects.count(), 2)
        self.assertTrue(AuditLog.objects.filter(model_name='Expense').exists())

    def test_product_branch_generates_code_and_stock(self):
        response = self.client.post('/api/workspace-records/', {
            'kind': 'product', 'record': {'branch': self.branch.pk, 'name': 'Safety Sign',
                'sku': '', 'cost_price': '12', 'selling_price': '20', 'initial_quantity': 7, 'reorder_level': 3}
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        product = Product.objects.get(pk=response.data['id'])
        self.assertTrue(product.sku.startswith('PRD-'))
        self.assertEqual(Inventory.objects.get(branch=self.branch, product=product).quantity, 7)

    def test_historical_backfill_is_idempotent(self):
        order = PurchaseOrder.objects.create(business=self.business, branch=self.branch, supplier=self.supplier,
                                             created_by=self.user, status='RECEIVED')
        item = PurchaseOrderItem.objects.create(purchase_order=order, product=self.products[0],
                                                 quantity=2, unit_cost=10, line_total=20)
        receipt = GoodsReceipt.objects.create(purchase_order=order, received_by=self.user)
        receipt.items.create(purchase_order_item=item, quantity_received=2)
        call_command('backfill_receipt_expenses', stdout=io.StringIO())
        self.assertFalse(Expense.objects.exists())
        call_command('backfill_receipt_expenses', apply=True, stdout=io.StringIO())
        call_command('backfill_receipt_expenses', apply=True, stdout=io.StringIO())
        self.assertEqual(Expense.objects.count(), 1)
        self.assertEqual(Expense.objects.get().payment_method, 'UNSPEC')

    def test_audit_hides_technical_requests_by_default(self):
        AuditLog.objects.create(business=self.business, user=self.user, action='OTHER', model_name='Request',
                                description='GET /workspace/procurement/ → 200')
        AuditLog.objects.create(business=self.business, user=self.user, action='CREATE', model_name='Product',
                                description='Product created.')
        self.client.force_authenticate(user=None)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get('/workspace/activity/'), 'GET /workspace/procurement/')
        self.assertContains(self.client.get('/workspace/activity/?requests=1'), 'GET /workspace/procurement/')
