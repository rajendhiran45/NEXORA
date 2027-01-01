
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    SupplierViewSet,
    PurchaseOrderViewSet,
    GoodsReceiptCreateView,
    GoodsReceiptListView,
)

router = DefaultRouter()
router.register('suppliers', SupplierViewSet, basename='supplier')
router.register('purchase-orders', PurchaseOrderViewSet, basename='purchase-order')

urlpatterns = router.urls + [
    path('goods-receipts/', GoodsReceiptListView.as_view()),
    path('goods-receipts/create/', GoodsReceiptCreateView.as_view()),
]
