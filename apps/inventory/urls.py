from rest_framework.routers import DefaultRouter
from .views import ProductViewSet, InventoryViewSet, StockMovementViewSet

router = DefaultRouter()
router.register('products', ProductViewSet, basename='product')
router.register('inventory', InventoryViewSet, basename='inventory')
router.register('stock-movements', StockMovementViewSet, basename='stock-movement')

urlpatterns = router.urls