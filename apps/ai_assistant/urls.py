from django.urls import path
from .views import BusinessAssistantView

urlpatterns = [
    path(
        'ask/',
        BusinessAssistantView.as_view(),
        name='business-assistant'
    ),
]