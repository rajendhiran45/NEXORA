from django.core.exceptions import ValidationError
from django.db import transaction

from apps.businesses.models import BusinessMember
from apps.branches.models import Branch, BranchAssignment


@transaction.atomic
def assign_manager(branch_id, member_id, *, replace=False):
    branch = Branch.objects.select_for_update().get(pk=branch_id)
    member = BusinessMember.objects.select_for_update().get(pk=member_id)
    if not branch.is_active or not member.is_active or member.business_id != branch.business_id:
        raise ValidationError('Choose an active team member and branch from the same business.')
    if member.role not in ('EMPLOYEE', 'MANAGER'):
        raise ValidationError('Choose an employee or branch manager.')
    if branch.manager_id and branch.manager_id != member.pk and not replace:
        raise ValidationError('This branch already has a manager. Use Change manager to replace them.')
    if branch.manager_id and branch.manager_id != member.pk:
        BranchAssignment.objects.filter(branch=branch, member_id=branch.manager_id).delete()
    if member.role == 'EMPLOYEE':
        member.branch_assignments.all().delete()
        member.role = 'MANAGER'
        member.save(update_fields=['role'])
    branch.manager = member
    branch.save(update_fields=['manager', 'updated_at'])
    BranchAssignment.objects.get_or_create(branch=branch, member=member)
    return branch


@transaction.atomic
def assign_employee(branch_id, member_id, *, demote_manager=False):
    branch = Branch.objects.select_for_update().get(pk=branch_id)
    member = BusinessMember.objects.select_for_update().get(pk=member_id)
    allowed_roles = ('EMPLOYEE', 'MANAGER') if demote_manager else ('EMPLOYEE',)
    if not branch.is_active or not member.is_active or member.business_id != branch.business_id or member.role not in allowed_roles:
        raise ValidationError('Choose an active employee and branch from the same business.')
    if member.role == 'MANAGER':
        # A demoted manager loses management access to every branch they managed.
        Branch.objects.filter(manager=member).update(manager=None)
        member.role = 'EMPLOYEE'
        member.save(update_fields=['role'])
    # Moving an employee gives billing one unambiguous home branch.
    member.branch_assignments.exclude(branch=branch).delete()
    return BranchAssignment.objects.get_or_create(branch=branch, member=member)[0]


def employee_billing_branch(user):
    from apps.businesses.access import primary_membership
    if not user.is_authenticated or user.is_superuser:
        return None
    member = primary_membership(user).filter(role='EMPLOYEE', business__is_active=True).first()
    if not member:
        return None
    assignment = BranchAssignment.objects.filter(
        member=member, branch__is_active=True, branch__business_id=member.business_id
    ).select_related('branch__business').order_by('assigned_at', 'pk').first()
    return assignment.branch if assignment else None
