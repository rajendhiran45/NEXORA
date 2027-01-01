
from .models import AuditLog


def create_audit_log(
    business,
    user,
    action,
    model_name,
    object_id=None,
    description='',
    ip_address=None
):
    return AuditLog.objects.create(
        business=business,
        user=user,
        action=action,
        model_name=model_name,
        object_id=str(object_id) if object_id is not None else '',
        description=description,
        ip_address=ip_address
    )
