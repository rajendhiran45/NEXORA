
from celery import shared_task

from apps.inventory.models import Inventory
from apps.businesses.models import BusinessMember
from apps.branches.models import BranchAssignment

from .models import Notification


@shared_task
def generate_low_stock_notification(inventory_id):

    try:
        inventory = Inventory.objects.select_related(
            'branch',
            'product',
            'branch__business'
        ).get(id=inventory_id)

    except Inventory.DoesNotExist:
        return 'Inventory record not found.'

    if inventory.quantity > inventory.reorder_level:
        return 'Stock level is not low.'

    branch = inventory.branch
    product = inventory.product

    # Notify active owners of the business.
    owner_ids = BusinessMember.objects.filter(
        business=branch.business,
        role='OWNER',
        is_active=True
    ).values_list('user_id', flat=True)

    # Notify active members assigned to this branch.
    assigned_ids = set(BranchAssignment.objects.filter(
        branch=branch, member__is_active=True, member__role='EMPLOYEE'
    ).values_list('member__user_id', flat=True))
    if branch.manager_id and branch.manager.is_active and branch.manager.role == 'MANAGER':
        assigned_ids.add(branch.manager.user_id)

    recipient_ids = set(owner_ids) | set(assigned_ids)

    message = (
        f'{product.name} has only {inventory.quantity} units '
        f'remaining at {branch.name}. '
        f'Reorder level: {inventory.reorder_level}.'
    )

    created_count = 0

    for user_id in recipient_ids:
        existing = Notification.objects.filter(
            recipient_id=user_id,
            branch=branch,
            product=product,
            notification_type='LOW_STOCK',
            is_read=False
        ).exists()

        if not existing:
            Notification.objects.create(
                recipient_id=user_id,
                branch=branch,
                product=product,
                notification_type='LOW_STOCK',
                title=f'Low stock: {product.name}',
                message=message
            )
            created_count += 1

    return f'{created_count} low-stock notifications created.'
