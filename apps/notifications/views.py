from apps.businesses.roles import RolePermission
from django.shortcuts import render

from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotFound

from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def get_queryset(self):
        return Notification.objects.filter(
            recipient=self.request.user
        ).select_related('branch', 'product')


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]

    def post(self, request, notification_id):
        try:
            notification = Notification.objects.get(
                id=notification_id,
                recipient=request.user
            )
        except Notification.DoesNotExist:
            raise NotFound('Notification not found.')

        notification.is_read = True
        notification.save(update_fields=['is_read'])

        return Response({
            'message': 'Notification marked as read.'
        })
