from django.contrib import admin
from django.urls import path, include
from django.contrib.auth.views import LoginView, LogoutView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from config.views import dashboard, workspace_page, register
from config.business_portal import developer_businesses, business_settings, billing, bill_detail, bill_print, add_billing_customer, my_branch
from config.workspace_records import WorkspaceRecordView, StockAdjustmentView
from config.insights import performance, notification_center, read_notification, approval_center, decide_approval
from config.stock_tools import smart_reordering, barcode_lookup, invoice_pdf, invoice_archive
from config.health import healthcheck

urlpatterns = [
    path('healthz/', healthcheck, name='healthcheck'),
    path('admin/', admin.site.urls),
    path('api/workspace-records/', WorkspaceRecordView.as_view()),
    path('api/stock-adjustments/', StockAdjustmentView.as_view()),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/', include('apps.businesses.urls')),
    path('api/', include('apps.branches.urls')),
    path('api/', include('apps.accounts.urls')),
    path('api/', include('apps.inventory.urls')),
    path('api/', include('apps.sales.urls')),
    path('api/', include('apps.procurement.urls')),
    path('api/', include('apps.finance.urls')),
    path('api/', include('apps.analytics.urls')),
    path('api/ml/', include('apps.forecasting.urls')),
    path('api/assistant/', include('apps.ai_assistant.urls')),
    path('api/notifications/', include('apps.notifications.urls')),
    path('api/', include('apps.audit_logs.urls')),
    path('', dashboard, name='dashboard'),
    path('workspace/profit-analytics/', performance, {'kind': 'profit'}, name='profit-analytics'),
    path('workspace/branch-performance/', performance, {'kind': 'branches'}, name='branch-performance'),
    path('workspace/notifications/', notification_center, name='notification-center'),
    path('workspace/notifications/<int:notification_id>/read/', read_notification, name='read-workspace-notification'),
    path('workspace/approvals/', approval_center, name='approval-center'),
    path('workspace/approvals/<int:approval_id>/decide/', decide_approval, name='decide-approval'),
    path('workspace/smart-reordering/', smart_reordering, name='smart-reordering'),
    path('workspace/barcodes/', barcode_lookup, name='barcode-lookup'),
    path('workspace/invoices/', invoice_archive, name='invoice-archive'),
    path('workspace/invoices/<int:sale_id>/pdf/', invoice_pdf, name='invoice-pdf'),
    path('workspace/my-branch/', my_branch, name='my-branch'),
    path('workspace/billing/customers/', add_billing_customer, name='add-billing-customer'),
    path('workspace/billing/', billing, name='billing'),
    path('workspace/billing/<int:sale_id>/print/', bill_print, name='bill-print'),
    path('workspace/billing/<int:sale_id>/', bill_detail, name='bill-detail'),
    path('workspace/business/', business_settings, name='business-settings'),
    path('workspace/business/<int:business_id>/', business_settings, name='business-settings-id'),
    path('workspace/business-directory/', developer_businesses, name='developer-businesses'),
    path('workspace/<slug:page>/', workspace_page, name='workspace-page'),
    path('register/', register, name='register'),
    path('login/', LoginView.as_view(
        template_name='frontend/login.html',
        redirect_authenticated_user=True,
        extra_context={'auth_mode': 'login'}
    ), name='login'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
]
