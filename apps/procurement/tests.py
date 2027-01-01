from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch
from apps.inventory.models import Product
from .models import Supplier, PurchaseOrder, PurchaseOrderItem
from .serializers import PurchaseOrderCreateSerializer


class PurchaseOrderTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='owner')
        self.business = Business.objects.create(name='Retail', email='retail@example.com', city='Trichy')
        BusinessMember.objects.create(user=self.user, business=self.business, role='OWNER')
        self.branch = Branch.objects.create(business=self.business, name='Main', city='Trichy')
        self.supplier = Supplier.objects.create(business=self.business, name='Supplier')
        self.products = [Product.objects.create(business=self.business, name=f'Product {i}',
                         sku=str(i), cost_price=10, selling_price=15) for i in range(2)]

    def test_order_saves_all_items(self):
        self.client.force_authenticate(self.user)
        response = self.client.post('/api/purchase-orders/', {
            'branch': self.branch.pk, 'supplier': self.supplier.pk,
            'items': [{'product': p.pk, 'quantity': 2, 'unit_cost': '10.00'} for p in self.products]
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(PurchaseOrderItem.objects.filter(purchase_order_id=response.data['id']).count(), 2)
        self.assertEqual(PurchaseOrder.objects.get().total_amount, 40)

    def test_other_business_cannot_order(self):
        outsider = get_user_model().objects.create_user(username='outsider')
        self.client.force_authenticate(outsider)
        response = self.client.post('/api/purchase-orders/', {
            'branch': self.branch.pk, 'supplier': self.supplier.pk,
            'items': [{'product': self.products[0].pk, 'quantity': 1, 'unit_cost': '10.00'}]
        }, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(PurchaseOrder.objects.exists())
