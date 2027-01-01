from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


def create_owner(username):
    from apps.businesses.models import Business, BusinessMember
    user = get_user_model().objects.create_user(username=username)
    business = Business.objects.create(name=username, email=f'{username}@example.com', city='City')
    BusinessMember.objects.create(user=user, business=business, role='OWNER')
    return user


class WorkspacePageTests(TestCase):
    def test_all_workspace_pages_render(self):
        self.client.force_login(create_owner('viewer'))
        for page in ('inventory', 'procurement', 'finance', 'branches',
                     'activity', 'forecasting', 'assistant'):
            with self.subTest(page=page):
                response = self.client.get(reverse('workspace-page', kwargs={'page': page}), follow=True)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'NEXORA')

    def test_unknown_page_returns_404(self):
        self.client.force_login(create_owner('viewer'))
        self.assertEqual(self.client.get('/workspace/unknown/').status_code, 404)

    def test_browser_api_collection_redirects_to_frontend(self):
        self.client.force_login(create_owner('browser'))
        for path, page in [('/api/products/', 'inventory'), ('/api/inventory/', 'inventory'),
                           ('/api/expenses/', 'finance')]:
            with self.subTest(path=path):
                response = self.client.get(path, HTTP_ACCEPT='text/html')
                self.assertRedirects(response, f'/workspace/{page}/', fetch_redirect_response=False)
                self.assertContains(self.client.get(response.url, follow=True), 'NEXORA')

    def test_api_json_remains_available(self):
        self.client.force_login(create_owner('jsonuser'))
        response = self.client.get('/api/products/', HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_dashboard_links_to_workspace_pages(self):
        self.client.force_login(create_owner('links'))
        response = self.client.get('/')
        for page in ('inventory', 'procurement', 'finance', 'forecasting', 'assistant', 'activity'):
            self.assertContains(response, f'href="/workspace/{page}/"')
        self.assertNotContains(response, 'href="/workspace/billing/"')

    def test_product_appears_in_inventory_frontend(self):
        from apps.businesses.models import Business, BusinessMember
        from apps.inventory.models import Product
        user = get_user_model().objects.create_user(username='catalog')
        business = Business.objects.create(name='Shop', email='shop@example.com', city='Trichy')
        BusinessMember.objects.create(user=user, business=business, role='OWNER')
        Product.objects.create(business=business, name='Test Rice', sku='RICE-001',
                               cost_price=40, selling_price=50)
        self.client.force_login(user)
        response = self.client.get('/workspace/inventory/')
        self.assertContains(response, 'Test Rice')
        self.assertContains(response, 'RICE-001')

    def test_shared_scripts_are_loaded_on_dashboard_and_workspace(self):
        self.client.force_login(create_owner('scripts'))
        dashboard = self.client.get('/')
        self.assertContains(dashboard, '/static/js/nexora.js')
        workspace = self.client.get('/workspace/inventory/')
        self.assertContains(workspace, '/static/js/nexora.js')
        self.assertContains(workspace, '/static/js/workflows.js')
        self.assertContains(workspace, 'window.NEXORA_PAGE')
