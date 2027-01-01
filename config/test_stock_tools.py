from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch
from apps.inventory.models import Product, Inventory
from apps.procurement.models import Supplier, PurchaseOrder, PurchaseOrderItem
from apps.sales.models import Sale, SaleItem
from config.stock_tools import reorder_suggestions


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class StockToolsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username='owner')
        self.employee = User.objects.create_user(username='employee')
        self.outsider = User.objects.create_user(username='outsider')
        self.business = Business.objects.create(name='Arena Fire Tamil', email='arena@example.com', city='Trichy')
        BusinessMember.objects.create(user=self.owner, business=self.business, role='OWNER')
        BusinessMember.objects.create(user=self.employee, business=self.business, role='EMPLOYEE')
        self.branch = Branch.objects.create(business=self.business, name='HQ', city='Trichy')
        from apps.branches.models import BranchAssignment
        BranchAssignment.objects.create(branch=self.branch, member=BusinessMember.objects.get(user=self.employee))
        self.product = Product.objects.create(business=self.business, name='Safety item', sku='SAFE-1', barcode='123456', cost_price=10, selling_price=20)
        self.stock = Inventory.objects.create(branch=self.branch, product=self.product, quantity=2, reorder_level=10)
        self.supplier = Supplier.objects.create(business=self.business, name='Supplier')

    def test_pdf_download_and_access(self):
        sale = Sale.objects.create(branch=self.branch, created_by=self.employee, subtotal=40, total_amount=40)
        SaleItem.objects.create(sale=sale, product=self.product, quantity=2, unit_price=20, line_total=40)
        self.client.force_login(self.employee)
        response = self.client.get(f'/workspace/invoices/{sale.pk}/pdf/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF-'))
        self.assertIn('attachment', response['Content-Disposition'])
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(f'/workspace/invoices/{sale.pk}/pdf/').status_code, 403)

    def test_reorder_creates_approval_and_accounts_for_incoming(self):
        self.assertEqual(reorder_suggestions(self.owner)[0]['suggested'], 18)
        self.client.force_login(self.owner)
        response = self.client.post('/workspace/smart-reordering/', {'stock': self.stock.pk, 'supplier': self.supplier.pk, 'quantity': 18})
        self.assertEqual(response.status_code, 302)
        order = PurchaseOrder.objects.get()
        self.assertEqual(order.status, 'DRAFT')
        self.assertEqual(order.approval.status, 'PENDING')
        self.assertEqual(reorder_suggestions(self.owner), [])
        self.client.post('/workspace/smart-reordering/', {'stock': self.stock.pk, 'supplier': self.supplier.pk, 'quantity': 18})
        self.assertEqual(PurchaseOrder.objects.count(), 1)
        self.client.force_login(self.employee)
        self.assertEqual(self.client.get('/workspace/smart-reordering/').status_code, 403)

    def test_barcode_lookup_and_assignment(self):
        self.client.force_login(self.employee)
        self.assertContains(self.client.get('/workspace/barcodes/', {'branch': self.branch.pk, 'code': '123456'}), 'Safety item')
        self.assertEqual(self.client.post('/workspace/barcodes/', {'branch': self.branch.pk, 'stock': self.stock.pk, 'barcode': '999'}).status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post('/workspace/barcodes/', {'branch': self.branch.pk, 'stock': self.stock.pk, 'barcode': '999'}).status_code, 302)
        self.product.refresh_from_db(); self.assertEqual(self.product.barcode, '999')
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get('/workspace/barcodes/', {'branch': self.branch.pk, 'code': '999'}).status_code, 403)
