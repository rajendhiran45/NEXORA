from django.db.models import Q
from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch, BranchAssignment


def primary_membership(user):
    if not user.is_authenticated:
        return BusinessMember.objects.none()
    first = BusinessMember.objects.filter(user=user, is_active=True).order_by('joined_at', 'pk').values_list('pk', flat=True).first()
    return BusinessMember.objects.filter(pk=first) if first else BusinessMember.objects.none()


def accessible_businesses(user):
    if not user.is_authenticated:
        return Business.objects.none()
    if user.is_superuser:
        return Business.objects.all()
    return Business.objects.filter(pk__in=primary_membership(user).values('business_id'))


def accessible_branches(user):
    if not user.is_authenticated:
        return Branch.objects.none()
    if user.is_superuser:
        return Branch.objects.all()
    memberships = primary_membership(user)
    owned = memberships.filter(role='OWNER').values_list('business_id', flat=True)
    from apps.branches.services import employee_billing_branch
    if memberships.filter(role='EMPLOYEE').exists():
        branch = employee_billing_branch(user)
        return Branch.objects.filter(pk=branch.pk) if branch else Branch.objects.none()
    assigned = BranchAssignment.objects.none().values_list('branch_id', flat=True)
    managed = memberships.filter(role='MANAGER').values_list('pk', flat=True)
    return Branch.objects.filter(Q(business_id__in=owned) | Q(pk__in=assigned) | Q(manager_id__in=managed)).distinct()
