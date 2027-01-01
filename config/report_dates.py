"""Local reporting dates without relying on MySQL's timezone tables."""
from datetime import datetime, time, timedelta
from django.utils import timezone


def day_start(day):
    return timezone.make_aware(datetime.combine(day, time.min), timezone.get_current_timezone())


def filter_sale_dates(queryset, start=None, end=None, field='created_at'):
    if start:
        queryset = queryset.filter(**{field + '__gte': day_start(start)})
    if end:
        queryset = queryset.filter(**{field + '__lt': day_start(end + timedelta(days=1))})
    return queryset


def local_day(value):
    return timezone.localtime(value).date() if timezone.is_aware(value) else value.date()
