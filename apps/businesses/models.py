from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError

class Business(models.Model):

    name = models.CharField(max_length=150)

    email = models.EmailField(unique=True)

    phone = models.CharField(max_length=15, blank=True)

    address = models.TextField(blank=True)

    city = models.CharField(max_length=100)

    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    loyalty_earn_step = models.DecimalField(max_digits=10, decimal_places=2, default=100)
    loyalty_point_value = models.DecimalField(max_digits=10, decimal_places=2, default=1)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
    

    


class BusinessMember(models.Model):

    ROLE_CHOICES = [
        ('OWNER', 'Owner'),
        ('MANAGER', 'Manager'),
        ('EMPLOYEE', 'Employee'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='business_memberships'
    )

    business = models.ForeignKey(
        Business,
        on_delete=models.PROTECT,
        related_name='members'
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES
    )

    is_active = models.BooleanField(default=True)

    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'business'],
                name='unique_user_business_membership'
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.business.name} ({self.role})"

    @property
    def display_label(self):
        full_name = ' '.join(self.user.get_full_name().split())
        username = self.user.get_username()
        if not full_name or full_name.casefold() == username.strip().casefold():
            return username
        return f'{full_name} · {username}'

