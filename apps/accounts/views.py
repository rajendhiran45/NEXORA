from apps.businesses.roles import RolePermission
from django.shortcuts import render


from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .serializers import EmployeeCreateSerializer


class EmployeeCreateView(generics.CreateAPIView):
    serializer_class = EmployeeCreateSerializer
    permission_classes = [IsAuthenticated, RolePermission]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        membership = user.business_memberships.first()
        assignment = membership.branch_assignments.first()

        return Response({
            'message': 'Employee created successfully.',
            'employee': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'business': membership.business.name,
                'branch': assignment.branch.name,
                'role': membership.role
            }
        }, status=status.HTTP_201_CREATED)
