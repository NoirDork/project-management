from functools import wraps
from django.shortcuts import get_object_or_404
from django.http import HttpResponseForbidden
from .models import Project, ProjectMembership


def get_user_role(user, project):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return 'manager'
    membership = ProjectMembership.objects.filter(user=user, project=project).first()
    return membership.role if membership else None


def has_permission(user, project, min_role='viewer'):
    role = get_user_role(user, project)
    if role is None:
        return False
    hierarchy = {'viewer': 0, 'member': 1, 'manager': 2}
    return hierarchy.get(role, -1) >= hierarchy.get(min_role, 0)


def project_permission(min_role='viewer', project_id_kwarg='project_id'):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.shortcuts import redirect
                return redirect('core:login')
            pid = kwargs.get(project_id_kwarg)
            if pid:
                project = get_object_or_404(Project, id=pid)
                if not has_permission(request.user, project, min_role):
                    return HttpResponseForbidden('You do not have permission.')
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def task_permission(min_role='viewer'):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.shortcuts import redirect
                return redirect('core:login')
            from .models import Task
            task_id = kwargs.get('task_id')
            if task_id:
                task = get_object_or_404(Task, id=task_id)
                project = task.project
                role = get_user_role(request.user, project)
                if role is None:
                    return HttpResponseForbidden('You do not have permission.')
                if min_role == 'member' and role == 'viewer':
                    return HttpResponseForbidden('Viewers cannot modify tasks.')
                if min_role == 'member' and role == 'member':
                    if not task.assign.filter(id=request.user.id).exists():
                        return HttpResponseForbidden('You can only edit tasks assigned to you.')
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
