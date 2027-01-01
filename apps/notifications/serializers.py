from rest_framework import serializers
from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):

    branch_name = serializers.CharField(
        source='branch.name',
        read_only=True
    )

    product_name = serializers.CharField(
        source='product.name',
        read_only=True
    )

    class Meta:
        model = Notification
        fields = [
            'id',
            'notification_type',
            'title',
            'message',
            'branch_name',
            'product_name',
            'is_read',
            'created_at'
        ]
        read_only_fields = fields