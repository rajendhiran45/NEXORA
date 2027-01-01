from django.db import connection, DatabaseError
from django.http import HttpResponse


def healthcheck(request):
    if request.method not in ('GET', 'HEAD'):
        return HttpResponse(status=405)
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError:
        return HttpResponse('Database unavailable', status=503, content_type='text/plain')
    return HttpResponse('OK', content_type='text/plain')
