from rest_framework import serializers
from .models import Branch


class BranchSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(
        source='business.name',
        read_only=True
    )

    class Meta:
        model = Branch
        fields = [
            'id',
            'business',
            'business_name',
            'name',
            'address',
            'city',
            'phone',
            'is_active',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']