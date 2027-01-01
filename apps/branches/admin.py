from django.contrib import admin
from .models import Branch, BranchAssignment


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'business', 'city', 'manager', 'is_active')
    list_filter = ('business', 'city', 'is_active')
    search_fields = ('name', 'city', 'business__name')
    readonly_fields = ('manager',)


@admin.register(BranchAssignment)
class BranchAssignmentAdmin(admin.ModelAdmin):
    list_display = ('member', 'branch', 'assigned_at')
    list_filter = ('branch',)
    search_fields = ('member__user__username', 'branch__name')
    readonly_fields = ('member', 'branch', 'assigned_at')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
