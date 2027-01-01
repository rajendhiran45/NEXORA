from apps.businesses.roles import RolePermission
from django.shortcuts import render

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, APIException

from .context_builder import build_business_context
from .services import generate_business_answer


class BusinessAssistantView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]

    def post(self, request):
        question = request.data.get('question', '')
        business_id = request.data.get('business_id')

        if not isinstance(question, str) or not question.strip():
            raise ValidationError({
                'question': 'Enter a business question.'
            })

        if len(question) > 2000:
            raise ValidationError({
                'question': 'Question cannot exceed 2000 characters.'
            })

        try:
            business_id = int(business_id)
        except (TypeError, ValueError):
            raise ValidationError({
                'business_id': 'Provide a valid business ID.'
            })

        try:
            context = build_business_context(
                request.user,
                business_id
            )
        except PermissionError:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied(
                'You do not have access to this business.'
            )

        try:
            answer = generate_business_answer(
                question.strip(),
                context
            )
        except ValueError as error:
            raise APIException(str(error))
        except Exception:
            raise APIException(
                'The AI service is temporarily unavailable. '
                'Please try again later.'
            )

        return Response({
            'business': context['business'],
            'question': question.strip(),
            'answer': answer,
            'data_period': context['period'],
            'data_source': 'NEXORA MySQL database'
        })
