from datetime import datetime, timezone as datetime_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch
from apps.sales.models import Sale


class DashboardReportingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='reporter')
        business = Business.objects.create(name='Shop', email='shop@example.com', city='City')
        BusinessMember.objects.create(user=self.user, business=business, role='OWNER')
        branch = Branch.objects.create(business=business, name='Main', city='City')
        for timestamp in [datetime(2026, 5, 31, 20, tzinfo=datetime_timezone.utc),
                          datetime(2026, 6, 1, 5, tzinfo=datetime_timezone.utc)]:
            sale = Sale.objects.create(branch=branch, created_by=self.user, subtotal=Decimal('25'),
                                       total_amount=Decimal('25'))
            Sale.objects.filter(pk=sale.pk).update(created_at=timestamp)
        self.client.force_login(self.user)

    def test_months_use_local_dates(self):
        response = self.client.get('/api/dashboard/', HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['monthly_sales']), 1)
        self.assertEqual(response.data['monthly_sales'][0]['month'], '2026-06-01')
        self.assertEqual(response.data['monthly_sales'][0]['revenue'], Decimal('50'))

    def test_date_range_uses_local_midnight(self):
        response = self.client.get('/api/dashboard/?start_date=2026-06-01&end_date=2026-06-01',
                                   HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['summary']['total_sales'], 2)
