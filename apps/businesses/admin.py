from django.contrib import admin
from .models import Business
from .models import BusinessMember


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'city', 'is_active', 'created_at')
    search_fields = ('name', 'email', 'city')
    list_filter = ('is_active', 'city')
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(BusinessMember)
class BusinessMemberAdmin(admin.ModelAdmin):
    list_display = ('user', 'business', 'role', 'is_active')
    list_filter = ('business', 'role', 'is_active')
    search_fields = ('user__username', 'business__name')