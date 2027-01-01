from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from apps.businesses.models import BusinessMember
from apps.audit_logs.services import create_audit_log
from apps.notifications.models import Notification
from .models import PurchaseOrder, PurchaseApproval


@transaction.atomic
def request_approval(order, user):
    order = PurchaseOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != 'DRAFT':
        raise ValidationError('Only draft orders can be submitted for approval.')
    approval, created = PurchaseApproval.objects.get_or_create(order=order, defaults={'requested_by': user})
    if not created:
        raise ValidationError('This order already has an approval request.')
    owners = BusinessMember.objects.filter(business=order.business, role='OWNER', is_active=True,
                                           user__is_active=True).values_list('user_id', flat=True)
    Notification.objects.bulk_create([Notification(recipient_id=uid, branch=order.branch,
        notification_type='APPROVAL', title=f'Purchase approval · PO #{order.pk}',
        message=f'{order.branch.name} requested approval for ₹{order.total_amount}.') for uid in owners])
    create_audit_log(order.business, user, 'CREATE', 'PurchaseApproval', approval.pk,
                     f'Purchase order #{order.pk} submitted for approval.')
    return approval


@transaction.atomic
def review_approval(approval_id, user, decision, note=''):
    approval = PurchaseApproval.objects.select_for_update().select_related('order__business', 'order__branch').get(pk=approval_id)
    order = PurchaseOrder.objects.select_for_update().get(pk=approval.order_id)
    if not user.is_superuser and not BusinessMember.objects.filter(
            user=user, business_id=order.business_id, role='OWNER', is_active=True).exists():
        raise PermissionDenied('Only the business owner can review purchase requests.')
    if decision not in ('APPROVED', 'REJECTED') or len(note) > 500:
        raise ValidationError('Choose a valid decision and keep notes under 500 characters.')
    if approval.status != 'PENDING' or order.status != 'DRAFT':
        raise ValidationError('This request has already been reviewed or the order has changed.')
    approval.status = decision
    approval.reviewed_by = user
    approval.reviewed_at = timezone.now()
    approval.note = note
    approval.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'note'])
    order.status = 'ORDERED' if decision == 'APPROVED' else 'CANCELLED'
    order.save(update_fields=['status'])
    Notification.objects.create(recipient=approval.requested_by, branch=order.branch, notification_type='APPROVAL',
        title=f'PO #{order.pk} {decision.lower()}', message=note or f'Your purchase request was {decision.lower()}.')
    create_audit_log(order.business, user, 'UPDATE', 'PurchaseApproval', approval.pk,
                     f'Purchase order #{order.pk} {decision.lower()}.')
    return approval
