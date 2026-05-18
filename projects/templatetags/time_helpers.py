from django import template
from django.utils import timezone

register = template.Library()


@register.filter
def relative_time(value):
    if not value:
        return ''
    now = timezone.now()
    diff = now - value
    seconds = int(diff.total_seconds())
    if seconds < 60:
        return 'just now'
    minutes = seconds // 60
    if minutes < 60:
        return f'{minutes} minute{"s" if minutes != 1 else ""} ago'
    hours = minutes // 60
    if hours < 24:
        return f'{hours} hour{"s" if hours != 1 else ""} ago'
    days = hours // 24
    if days < 30:
        return f'{days} day{"s" if days != 1 else ""} ago'
    months = days // 30
    return f'{months} month{"s" if months != 1 else ""} ago'
