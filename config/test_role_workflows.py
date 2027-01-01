from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch, BranchAssignment
from apps.inventory.models import Product, Inventory
from apps.sales.models import Sale


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RoleWorkflowTests(TestCase):
    def setUp(self):
        self.business = Business.objects.create(name='Shop', email='shop@example.com', city='Chennai')
        self.main = Branch.objects.create(business=self.business, name='Main', city='Chennai')
        self.other = Branch.objects.create(business=self.business, name='Other', city='Chennai')
        self.users = {}
        self.members = {}
        for role in ['OWNER', 'MANAGER', 'EMPLOYEE']:
            user = get_user_model().objects.create_user(username=role.lower())
            member = BusinessMember.objects.create(user=user, business=self.business, role=role)
            self.users[role] = user
            self.members[role] = member
            if role == 'MANAGER':
                from apps.branches.services import assign_manager
                assign_manager(self.main.pk, member.pk)
            elif role == 'EMPLOYEE':
                BranchAssignment.objects.create(member=member, branch=self.main)
        self.product = Product.objects.create(business=self.business, name='Rice', sku='R1', cost_price=10, selling_price=20)
        self.stock = Inventory.objects.create(branch=self.main, product=self.product, quantity=10)

    def test_landing_and_registration(self):
        self.assertContains(self.client.get('/'), 'Register a business')
        response = self.client.post('/register/', {
            'name': 'New Shop', 'email': 'new@example.com', 'city': 'City', 'branch_name': 'Main',
            'username': 'newowner', 'owner_email': 'owner@example.com', 'password': 'UsefulPass879!'
        })
        self.assertRedirects(response, '/')
        member = BusinessMember.objects.get(user__username='newowner')
        self.assertEqual(member.role, 'OWNER')
        self.assertTrue(member.business.branches.filter(name='Main').exists())

    def test_owner_creates_branch_and_assigns_manager(self):
        self.client.force_login(self.users['OWNER'])
        response = self.client.post('/workspace/business/', {'action': 'branch', 'name': 'Third', 'city': 'City'})
        self.assertEqual(response.status_code, 302)
        branch = self.business.branches.get(name='Third')
        response = self.client.post('/workspace/business/', {
            'action': 'manager', 'member': self.members['MANAGER'].pk, 'branch': branch.pk
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(BranchAssignment.objects.filter(member=self.members['MANAGER'], branch=branch).exists())

    def test_manager_assigns_employees_only_in_own_branch(self):
        self.client.force_login(self.users['MANAGER'])
        self.assertEqual(self.client.post('/workspace/business/', {
            'action': 'branch', 'name': 'Forbidden', 'city': 'City'
        }).status_code, 403)
        self.assertEqual(self.client.post('/workspace/business/', {
            'action': 'manager', 'member': self.members['EMPLOYEE'].pk, 'branch': self.main.pk
        }).status_code, 403)
        response = self.client.post('/workspace/business/', {
            'action': 'team', 'username': 'newstaff', 'email': 'staff@example.com',
            'password': 'UsefulPass879!', 'branch': self.main.pk
        })
        self.assertEqual(response.status_code, 302)
        member = BusinessMember.objects.get(user__username='newstaff')
        self.assertEqual(member.role, 'EMPLOYEE')
        self.assertTrue(member.branch_assignments.filter(branch=self.main).exists())
        response = self.client.post('/workspace/business/', {
            'action': 'assign', 'member': member.pk, 'branch': self.other.pk
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(member.branch_assignments.filter(branch=self.other).exists())

    def test_employee_bills_and_prints_without_finance_access(self):
        self.client.force_login(self.users['EMPLOYEE'])
        self.assertEqual(self.client.get('/workspace/finance/').status_code, 403)
        self.assertEqual(self.client.get('/api/expenses/', HTTP_ACCEPT='application/json').status_code, 403)
        self.assertEqual(self.client.get('/workspace/business/').status_code, 403)
        response = self.client.post('/workspace/billing/', {
            'branch': self.main.pk, 'product': [self.product.pk], 'quantity': [2]
        })
        sale = Sale.objects.get()
        self.assertRedirects(response, f'/workspace/billing/{sale.pk}/')
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 8)
        self.assertContains(self.client.get(f'/workspace/billing/{sale.pk}/'), 'Print invoice')
        self.assertContains(self.client.get(f'/workspace/billing/{sale.pk}/print/'), 'Invoice')

    def test_branch_has_only_one_manager(self):
        from django.core.exceptions import ValidationError
        from apps.branches.services import assign_manager
        alternate = get_user_model().objects.create_user(username='alternate')
        member = BusinessMember.objects.create(user=alternate, business=self.business, role='EMPLOYEE')
        with self.assertRaises(ValidationError):
            assign_manager(self.main.pk, member.pk)
        self.main.refresh_from_db()
        self.assertEqual(self.main.manager_id, self.members['MANAGER'].pk)
        assign_manager(self.main.pk, member.pk, replace=True)
        self.main.refresh_from_db()
        self.assertEqual(self.main.manager_id, member.pk)
        self.assertFalse(BranchAssignment.objects.filter(branch=self.main, member=self.members['MANAGER']).exists())

    def test_owner_sees_branch_roster(self):
        self.client.force_login(self.users['OWNER'])
        response = self.client.get('/workspace/business/')
        self.assertContains(response, 'Branch manager')
        self.assertContains(response, 'manager')
        self.assertContains(response, 'employee')
        self.assertContains(response, 'No manager assigned')
        self.assertNotContains(response, 'All systems operational')

    def test_owner_can_demote_manager_to_employee(self):
        self.client.force_login(self.users['OWNER'])
        response = self.client.post('/workspace/business/', {
            'action': 'assign', 'member': self.members['MANAGER'].pk, 'branch': self.other.pk
        })
        self.assertEqual(response.status_code, 302)
        self.members['MANAGER'].refresh_from_db()
        self.main.refresh_from_db()
        self.assertEqual(self.members['MANAGER'].role, 'EMPLOYEE')
        self.assertIsNone(self.main.manager_id)
        self.assertEqual(list(self.members['MANAGER'].branch_assignments.values_list('branch_id', flat=True)), [self.other.pk])

    def test_manager_cannot_demote_another_manager(self):
        self.client.force_login(self.users['MANAGER'])
        response = self.client.post('/workspace/business/', {
            'action': 'assign', 'member': self.members['MANAGER'].pk, 'branch': self.main.pk
        })
        self.assertEqual(response.status_code, 200)
        self.members['MANAGER'].refresh_from_db()
        self.assertEqual(self.members['MANAGER'].role, 'MANAGER')

    def test_roster_avoids_duplicate_names(self):
        user = self.users['EMPLOYEE']
        user.first_name = 'Employee'
        user.save()
        self.client.force_login(self.users['OWNER'])
        response = self.client.get('/workspace/business/')
        self.assertContains(response, '<li>employee</li>', html=True)
        self.assertNotContains(response, 'Employee · employee')

    def test_login_has_accessible_password_toggle(self):
        response = self.client.get('/login/')
        self.assertContains(response, 'aria-label="Show password"')
        self.assertContains(response, 'type="password"')
        self.assertContains(response, 'character-pupils')
        self.assertContains(response, 'hand-left')

    def test_billing_error_is_readable(self):
        self.client.force_login(self.users['EMPLOYEE'])
        response = self.client.post('/workspace/billing/', {
            'product': [self.product.pk], 'quantity': [11]
        })
        self.assertContains(response, 'Insufficient stock for Rice. Available: 10.')
        self.assertContains(response, 'Invoice could not be created')
        self.assertNotContains(response, 'ErrorDetail')
        self.assertFalse(Sale.objects.exists())
