from django.test import TestCase

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch, BranchAssignment


User = get_user_model()


class BranchSecurityTests(APITestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username='owner_test',
            password='TestPassword123!'
        )

        self.manager = User.objects.create_user(
            username='manager_test',
            password='TestPassword123!'
        )

        self.employee = User.objects.create_user(
            username='employee_test',
            password='TestPassword123!'
        )

        self.business_a = Business.objects.create(
            name='ABC Test Retail',
            email='abc_test@example.com',
            city='Trichy'
        )

        self.business_b = Business.objects.create(
            name='XYZ Test Stores',
            email='xyz_test@example.com',
            city='Chennai'
        )

        owner_membership = BusinessMember.objects.create(
            user=self.owner,
            business=self.business_a,
            role='OWNER'
        )

        manager_membership = BusinessMember.objects.create(
            user=self.manager,
            business=self.business_a,
            role='MANAGER'
        )

        employee_membership = BusinessMember.objects.create(
            user=self.employee,
            business=self.business_a,
            role='EMPLOYEE'
        )

        self.branch_a1 = Branch.objects.create(
            business=self.business_a,
            name='Main Branch',
            address='Main Street',
            city='Trichy'
        )

        self.branch_a2 = Branch.objects.create(
            business=self.business_a,
            name='City Branch',
            address='City Road',
            city='Karur'
        )

        self.branch_b = Branch.objects.create(
            business=self.business_b,
            name='XYZ Main Branch',
            address='Central Road',
            city='Chennai'
        )

        self.branch_a1.manager = manager_membership
        self.branch_a1.save(update_fields=['manager'])

        BranchAssignment.objects.create(
            member=employee_membership,
            branch=self.branch_a1
        )

    def get_branch_ids(self):
        response = self.client.get('/api/branches/')

        self.assertEqual(response.status_code, 200)

        return {
            item['id']
            for item in response.data['results']
        } if isinstance(response.data, dict) else {
            item['id'] for item in response.data
        }

    def test_owner_can_view_all_own_business_branches(self):
        self.client.force_authenticate(user=self.owner)

        branch_ids = self.get_branch_ids()

        self.assertEqual(
            branch_ids,
            {self.branch_a1.id, self.branch_a2.id}
        )

    def test_manager_can_view_assigned_branch_only(self):
        self.client.force_authenticate(user=self.manager)

        branch_ids = self.get_branch_ids()

        self.assertEqual(
            branch_ids,
            {self.branch_a1.id}
        )

    def test_employee_can_view_assigned_branch_only(self):
        self.client.force_authenticate(user=self.employee)

        branch_ids = self.get_branch_ids()

        self.assertEqual(
            branch_ids,
            {self.branch_a1.id}
        )

    def test_user_cannot_view_another_business_branch(self):
        self.client.force_authenticate(user=self.owner)

        branch_ids = self.get_branch_ids()

        self.assertNotIn(self.branch_b.id, branch_ids)

    def test_branch_creation_is_not_allowed_through_api(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(
            '/api/branches/',
            {
                'business': self.business_a.id,
                'name': 'Unauthorized Branch',
                'address': 'Test Road',
                'city': 'Trichy'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 405)
