from django.db import models
from apps.businesses.models import Business
from apps.businesses.models import BusinessMember
from django.core.exceptions import ValidationError

class Branch(models.Model):

    business = models.ForeignKey(
        Business,
        on_delete=models.PROTECT,
        related_name='branches'
    )

    manager = models.ForeignKey(
        BusinessMember, on_delete=models.PROTECT, null=True, blank=True,
        related_name='managed_branches',
    )

    name = models.CharField(max_length=150)

    address = models.TextField(blank=True)

    city = models.CharField(max_length=100)

    phone = models.CharField(max_length=15, blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['business', 'name'],
                name='unique_branch_name_per_business'
            )
        ]

    def __str__(self):
        return f"{self.name} - {self.business.name}"




class BranchAssignment(models.Model):

    member = models.ForeignKey(
        BusinessMember,
        on_delete=models.PROTECT,
        related_name='branch_assignments'
    )

    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name='assignments'
    )

    assigned_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.member_id and self.branch_id:
            if self.member.business_id != self.branch.business_id:
                raise ValidationError(
                    "Member and branch must belong to the same business."
                )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['member', 'branch'],
                name='unique_member_branch_assignment'
            )
        ]

    def __str__(self):
        return f"{self.member.user.username} - {self.branch.name}"