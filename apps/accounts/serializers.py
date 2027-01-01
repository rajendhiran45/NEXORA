
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch, BranchAssignment

User = get_user_model()


class EmployeeCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=8)

    business = serializers.PrimaryKeyRelatedField(
        queryset=Business.objects.all()
    )
    branch = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.all()
    )

    def validate(self, attrs):
        request_user = self.context['request'].user
        business = attrs['business']
        branch = attrs['branch']

        if User.objects.filter(username=attrs['username']).exists():
            raise serializers.ValidationError({
                'username': 'This username already exists.'
            })

        from apps.businesses.access import accessible_businesses
        if not request_user.is_superuser and not accessible_businesses(request_user).filter(pk=business.pk).exists():
            raise serializers.ValidationError('You cannot create employees for this business.')
        if branch.business_id != business.id:
            raise serializers.ValidationError(
                'Branch does not belong to this business.'
            )

        membership = BusinessMember.objects.filter(
            user=request_user,
            business=business,
            is_active=True
        ).first()

        if not membership or membership.role not in ['OWNER', 'MANAGER']:
            raise serializers.ValidationError(
                'You cannot create employees for this business.'
            )

        if membership.role == 'MANAGER':
            assigned = branch.manager_id == membership.pk

            if not assigned:
                raise serializers.ValidationError(
                    'You can only manage your assigned branches.'
                )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        business = validated_data.pop('business')
        branch = validated_data.pop('branch')
        password = validated_data.pop('password')

        user = User.objects.create_user(
            password=password,
            **validated_data
        )

        membership = BusinessMember.objects.create(
            user=user,
            business=business,
            role='EMPLOYEE'
        )

        BranchAssignment.objects.create(
            member=membership,
            branch=branch
        )

        return user
