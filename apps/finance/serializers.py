
from rest_framework import serializers
from django.db.models import Q

from apps.branches.models import Branch, BranchAssignment
from apps.businesses.models import BusinessMember

from .models import Expense, ExpenseCategory


def accessible_branches(user):
    from apps.businesses.access import accessible_branches
    return accessible_branches(user)


class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = '__all__'
        read_only_fields = ['id']


class ExpenseSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(
        source='branch.name', read_only=True
    )
    category_name = serializers.CharField(
        source='category.name', read_only=True
    )

    class Meta:
        model = Expense
        fields = '__all__'
        read_only_fields = ['id', 'recorded_by', 'created_at', 'goods_receipt']

    def validate(self, attrs):
        branch = attrs['branch']
        category = attrs['category']

        if not accessible_branches(
            self.context['request'].user
        ).filter(id=branch.id).exists():
            raise serializers.ValidationError(
                'You do not have access to this branch.'
            )

        if category.business_id != branch.business_id:
            raise serializers.ValidationError(
                'Category and branch must belong to the same business.'
            )

        return attrs

    def create(self, validated_data):
        user = self.context['request'].user
        validated_data['recorded_by'] = user
        expense = super().create(validated_data)
        from apps.audit_logs.services import create_audit_log
        create_audit_log(expense.branch.business, user, 'CREATE', 'Expense', expense.pk,
                         f'Expense #{expense.pk} recorded.')
        return expense
