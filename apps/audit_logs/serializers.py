
from rest_framework import serializers
from .models import AuditLog
from apps.audit_logs.services import create_audit_log

class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source='user.username',
        read_only=True,
        default='Deleted user'
    )

    class Meta:
        model = AuditLog
        fields = [
            'id',
            'business',
            'user',
            'username',
            'action',
            'model_name',
            'object_id',
            'description',
            'ip_address',
            'created_at'
        ]
        read_only_fields = fields
