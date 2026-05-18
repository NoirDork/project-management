from django import template
from projects.permissions import get_user_role, has_permission

register = template.Library()


@register.filter
def user_role(project, user):
    return get_user_role(user, project) or ''


@register.filter
def can_manage(project, user):
    return has_permission(user, project, 'manager')


@register.filter
def can_edit(project, user):
    return has_permission(user, project, 'member')


@register.filter
def can_view(project, user):
    return has_permission(user, project, 'viewer')
