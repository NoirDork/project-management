import json
import re
import uuid
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, FileResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Q, Count
from django.utils import timezone
from django.utils.text import slugify
from .models import (
    Project, Task, Comment, TaskFile, SubTask, BoardColumn,
    ProjectMembership, TaskDependency, RecurringConfig, CustomField,
    CustomFieldValue, Notification, Mention, SavedFilter, EmailInvitation,
)
from .forms import (
    TaskForm, ProjectForm, CommentForm, SubTaskForm, BoardColumnForm,
    CustomFieldForm, EmailInviteForm, SavedFilterForm, RecurringConfigForm,
)
from .permissions import project_permission, task_permission, has_permission, get_user_role
from .ai_client import suggest_task_fields


def ensure_columns(project):
    if not project.columns.exists():
        BoardColumn.objects.create(project=project, name='To Do', order=0, color='#6c757d', column_type='todo')
        BoardColumn.objects.create(project=project, name='Doing', order=1, color='#007bff', column_type='doing')
        BoardColumn.objects.create(project=project, name='Done', order=2, color='#28a745', column_type='done')


def apply_ai_subtasks_from_post(task, request):
    """Create SubTask rows from JSON array in POST field ai_subtasks_json (AI preview). Skips duplicate titles."""
    raw = (request.POST.get('ai_subtasks_json') or '').strip()
    if not raw:
        return
    try:
        titles = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return
    if not isinstance(titles, list):
        return
    existing = {s.title.strip().lower() for s in task.subtasks.all()}
    for title in titles:
        t = str(title).strip()[:200]
        if not t:
            continue
        key = t.lower()
        if key in existing:
            continue
        SubTask.objects.create(task=task, title=t)
        existing.add(key)


def send_notification(user, message, link='', ntype='assigned'):
    notif = Notification.objects.create(user=user, message=message, link=link, notification_type=ntype)
    try:
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'notifications_{user.id}',
            {'type': 'send_notification', 'message': message, 'link': link}
        )
    except Exception:
        pass
    return notif


def projects(request):
    if request.user.is_authenticated:
        my_projects = Project.objects.filter(
            Q(memberships__user=request.user) | Q(assign=request.user)
        ).distinct()
    else:
        my_projects = Project.objects.all()
    context = {
        'projects': my_projects,
        'tasks': Task.objects.all(),
    }
    return render(request, 'projects/projects.html', context)


@project_permission('viewer')
def project_detail(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    ensure_columns(project)
    tasks = project.tasks.filter(parent__isnull=True)
    columns = project.columns.all()
    members = project.memberships.select_related('user').all()
    context = {
        'project': project,
        'tasks': tasks,
        'columns': columns,
        'members': members,
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/project_detail.html', context)


@login_required
def new_project(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = form.save()
            ensure_columns(project)
            ProjectMembership.objects.get_or_create(
                project=project, user=request.user, defaults={'role': 'manager'}
            )
            return redirect('projects:projects')
    else:
        form = ProjectForm()
    return render(request, 'projects/new_project.html', {'form': form})


@project_permission('manager')
def project_edit(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            return redirect('projects:project-detail', project_id=project.id)
    else:
        form = ProjectForm(instance=project)
    return render(request, 'projects/project_edit.html', {'form': form, 'project': project})


@project_permission('manager')
def project_delete(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        project.delete()
        return redirect('projects:projects')
    return render(request, 'projects/project_confirm_delete.html', {'project': project})


@login_required
def new_task(request):
    project_id = request.GET.get('project')
    parent_id = request.GET.get('parent')
    project = None
    parent = None
    if project_id:
        project = get_object_or_404(Project, id=project_id)
    if parent_id:
        parent = get_object_or_404(Task, id=parent_id)
        project = parent.project
    if request.method == 'POST':
        form = TaskForm(request.POST, project=project)
        if form.is_valid():
            task = form.save(commit=False)
            if parent:
                task.parent = parent
            task.save()
            form.save_m2m()
            apply_ai_subtasks_from_post(task, request)
            p = task.project
            ensure_columns(p)
            col = p.columns.filter(column_type='todo').first()
            if col:
                task.column = col
                task.save(update_fields=['column'])
            for u in task.assign.all():
                if u != request.user:
                    send_notification(u, f'You were assigned to "{task.task_name}"',
                                      f'/projects/task/{task.id}/', 'assigned')
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'status': 'ok', 'task_id': task.id})
            return redirect('projects:kanban', project_id=p.id)
    else:
        form = TaskForm(project=project)
    return render(request, 'projects/new_task.html', {'form': form, 'project': project, 'parent': parent})


@task_permission('viewer')
def task_detail(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    comments = task.comments.select_related('author').all()
    files = task.files.all()
    subtasks = task.subtasks.all()
    children = task.children.all()
    custom_fields = task.project.custom_fields.all()
    custom_values = {cv.field_id: cv.value for cv in task.custom_values.all()}
    dependencies = task.dependencies.select_related('depends_on').all()
    comment_form = CommentForm()
    subtask_form = SubTaskForm()
    total_subtasks = subtasks.count()
    completed_subtasks = subtasks.filter(is_completed=True).count()
    context = {
        'task': task,
        'comments': comments,
        'files': files,
        'subtasks': subtasks,
        'children': children,
        'custom_fields': custom_fields,
        'custom_values': custom_values,
        'dependencies': dependencies,
        'comment_form': comment_form,
        'subtask_form': subtask_form,
        'total_subtasks': total_subtasks,
        'completed_subtasks': completed_subtasks,
        'user_role': get_user_role(request.user, task.project),
        'project_members': task.project.memberships.select_related('user').all(),
    }
    return render(request, 'projects/task_detail.html', context)


@task_permission('member')
def task_edit(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task)
        if form.is_valid():
            form.save()
            apply_ai_subtasks_from_post(task, request)
            return redirect('projects:task-detail', task_id=task.id)
    else:
        form = TaskForm(instance=task)
    return render(request, 'projects/task_edit.html', {'form': form, 'task': task})


@task_permission('member')
def task_delete(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    project_id = task.project.id
    role = get_user_role(request.user, task.project)
    if role not in ('manager',) and not request.user.is_superuser:
        return HttpResponseForbidden('Only managers can delete tasks.')
    if request.method == 'POST':
        task.delete()
        return redirect('projects:kanban', project_id=project_id)
    return redirect('projects:task-detail', task_id=task_id)


@login_required
def task_update_status(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        column_id = request.POST.get('column_id')
        status_val = request.POST.get('status')
        order = request.POST.get('order', 0)
        if column_id:
            col = get_object_or_404(BoardColumn, id=column_id, project=task.project)
            old_status = task.status
            task.column = col
            task.status = col.column_type if col.column_type != 'custom' else col.name.lower()
            task.order = int(order)
            task.save(update_fields=['column', 'status', 'order'])
            if old_status != task.status:
                for u in task.assign.all():
                    if u != request.user:
                        send_notification(u, f'"{task.task_name}" moved to {col.name}',
                                          f'/projects/task/{task.id}/', 'status_changed')
        elif status_val:
            col = task.project.columns.filter(column_type=status_val).first()
            if col:
                task.column = col
                task.status = status_val
                task.save(update_fields=['column', 'status'])
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok'})
    return redirect('projects:kanban', project_id=task.project.id)


@project_permission('viewer')
def kanban_board(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    ensure_columns(project)
    columns = project.columns.prefetch_related('tasks').all()
    unassigned = project.tasks.filter(column__isnull=True, parent__isnull=True)
    if unassigned.exists():
        default_col = columns.filter(column_type='todo').first()
        if default_col:
            unassigned.update(column=default_col)
    column_data = []
    for col in columns:
        tasks = (
            col.tasks.filter(parent__isnull=True)
            .order_by('order', 'created_at')
            .annotate(
                subtask_total=Count('subtasks'),
                subtask_done=Count('subtasks', filter=Q(subtasks__is_completed=True)),
            )
        )
        column_data.append({'column': col, 'tasks': tasks})
    context = {
        'project': project,
        'column_data': column_data,
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/kanban.html', context)


@project_permission('viewer')
def task_list(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    tasks = project.tasks.filter(parent__isnull=True).select_related('column')
    filter_type = request.GET.get('filter', '')
    if filter_type == 'my_tasks' and request.user.is_authenticated:
        tasks = tasks.filter(assign=request.user)
    elif filter_type == 'in_progress':
        tasks = tasks.filter(column__column_type='doing')
    elif filter_type == 'overdue':
        tasks = tasks.filter(due_date__lt=timezone.now().date()).exclude(column__column_type='done')
    context = {
        'project': project,
        'tasks': tasks,
        'current_filter': filter_type,
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/task_list.html', context)


@login_required
def add_comment(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        content = request.POST.get('content', '')
        if content.strip():
            comment = Comment.objects.create(task=task, author=request.user, content=content)
            mentioned_usernames = re.findall(r'@(\w+)', content)
            for username in mentioned_usernames:
                try:
                    mentioned_user = User.objects.get(username=username)
                    Mention.objects.get_or_create(comment=comment, user=mentioned_user)
                    send_notification(mentioned_user,
                                      f'{request.user.get_full_name() or request.user.username} mentioned you in "{task.task_name}"',
                                      f'/projects/task/{task.id}/', 'mentioned')
                except User.DoesNotExist:
                    pass
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'status': 'ok',
                    'author': request.user.get_full_name() or request.user.username,
                    'content': comment.content,
                    'created_at': 'just now',
                })
    return redirect('projects:task-detail', task_id=task_id)


@login_required
def upload_file(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        files = request.FILES.getlist('file')
        created = []
        for f in files:
            tf = TaskFile.objects.create(task=task, file=f, uploaded_by=request.user)
            created.append({'id': tf.id, 'name': tf.filename(), 'is_image': tf.is_image(), 'is_pdf': tf.is_pdf()})
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'files': created})
    return redirect('projects:task-detail', task_id=task_id)


def download_file(request, file_id):
    task_file = get_object_or_404(TaskFile, id=file_id)
    return FileResponse(task_file.file.open(), as_attachment=True, filename=task_file.filename())


def preview_file(request, file_id):
    task_file = get_object_or_404(TaskFile, id=file_id)
    if task_file.is_image():
        return FileResponse(task_file.file.open(), content_type=f'image/{task_file.extension()[1:]}')
    elif task_file.is_pdf():
        return FileResponse(task_file.file.open(), content_type='application/pdf')
    return FileResponse(task_file.file.open(), as_attachment=True, filename=task_file.filename())


@login_required
def add_subtask(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        title = request.POST.get('title', '')
        if title.strip():
            st = SubTask.objects.create(task=task, title=title)
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'status': 'ok', 'id': st.id, 'title': st.title})
    return redirect('projects:task-detail', task_id=task_id)


@login_required
def toggle_subtask(request, subtask_id):
    subtask = get_object_or_404(SubTask, id=subtask_id)
    if request.method == 'POST':
        subtask.is_completed = not subtask.is_completed
        subtask.save()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'completed': subtask.is_completed})
    return redirect('projects:task-detail', task_id=subtask.task.id)


def search_tasks(request):
    query = request.GET.get('q', '')
    tasks = Task.objects.filter(task_name__icontains=query) if query else Task.objects.none()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        results = [{'id': t.id, 'name': t.task_name, 'project': t.project.name} for t in tasks[:20]]
        return JsonResponse({'results': results})
    context = {'tasks': tasks, 'query': query}
    return render(request, 'projects/search.html', context)


@project_permission('viewer')
def progress_report(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    tasks = project.tasks.all()
    total = tasks.count()
    completed = tasks.filter(column__column_type='done').count()
    incomplete = total - completed
    percentage = (completed / total * 100) if total > 0 else 0
    context = {
        'project': project,
        'total': total,
        'completed': completed,
        'incomplete': incomplete,
        'percentage': percentage,
    }
    return render(request, 'projects/progress_report.html', context)


@project_permission('viewer')
def gantt_view(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    tasks = project.tasks.filter(parent__isnull=True).order_by('created_at')
    task_data = []
    for t in tasks:
        start = t.created_at.strftime('%Y-%m-%d')
        end = t.due_date.strftime('%Y-%m-%d') if t.due_date else (t.created_at + timedelta(days=7)).strftime('%Y-%m-%d')
        deps = ','.join([str(d.depends_on.id) for d in t.dependencies.all()])
        task_data.append({
            'id': str(t.id),
            'name': t.task_name,
            'start': start,
            'end': end,
            'progress': 100 if t.column and t.column.column_type == 'done' else (50 if t.column and t.column.column_type == 'doing' else 0),
            'dependencies': deps,
            'priority': t.priority,
        })
    context = {
        'project': project,
        'task_data_json': json.dumps(task_data),
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/gantt.html', context)


@project_permission('viewer')
def calendar_view(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    tasks = project.tasks.filter(due_date__isnull=False)
    events = []
    colors = {'low': '#17a2b8', 'medium': '#ffc107', 'high': '#dc3545'}
    for t in tasks:
        events.append({
            'id': t.id,
            'title': t.task_name,
            'start': t.due_date.strftime('%Y-%m-%d'),
            'color': colors.get(t.priority, '#6c757d'),
            'url': f'/projects/task/{t.id}/',
        })
    context = {
        'project': project,
        'events_json': json.dumps(events),
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/calendar.html', context)


@project_permission('viewer')
def burndown_view(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    tasks = project.tasks.all()
    total = tasks.count()
    start_date = project.add_date
    end_date = project.dead_line
    if not start_date or not end_date or total == 0:
        context = {'project': project, 'chart_data_json': json.dumps({})}
        return render(request, 'projects/burndown.html', context)
    days_total = (end_date - start_date).days or 1
    labels = []
    ideal = []
    actual = []
    current = start_date
    while current <= min(end_date, timezone.now().date()):
        labels.append(current.strftime('%m/%d'))
        day_num = (current - start_date).days
        ideal.append(round(total - (total * day_num / days_total), 1))
        done_by_date = tasks.filter(column__column_type='done', updated_at__date__lte=current).count()
        actual.append(total - done_by_date)
        current += timedelta(days=1)
    chart_data = {'labels': labels, 'ideal': ideal, 'actual': actual, 'total': total}
    context = {
        'project': project,
        'chart_data_json': json.dumps(chart_data),
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/burndown.html', context)


@project_permission('viewer')
def analytics_view(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    members = project.memberships.select_related('user').all()
    member_stats = []
    for m in members:
        user = m.user
        assigned = project.tasks.filter(assign=user).count()
        completed = project.tasks.filter(assign=user, column__column_type='done').count()
        overdue = project.tasks.filter(
            assign=user, due_date__lt=timezone.now().date()
        ).exclude(column__column_type='done').count()
        member_stats.append({
            'user': user,
            'assigned': assigned,
            'completed': completed,
            'overdue': overdue,
        })
    member_stats.sort(key=lambda x: x['completed'], reverse=True)
    context = {
        'project': project,
        'member_stats': member_stats,
        'stats_json': json.dumps([{
            'name': s['user'].get_full_name() or s['user'].username,
            'completed': s['completed'],
            'overdue': s['overdue'],
            'assigned': s['assigned'],
        } for s in member_stats]),
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/analytics.html', context)


@project_permission('manager')
def manage_columns(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    ensure_columns(project)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            form = BoardColumnForm(request.POST)
            if form.is_valid():
                col = form.save(commit=False)
                col.project = project
                col.order = project.columns.count()
                col.save()
        elif action == 'delete':
            col_id = request.POST.get('column_id')
            col = get_object_or_404(BoardColumn, id=col_id, project=project)
            if col.column_type == 'custom':
                default_col = project.columns.filter(column_type='todo').first()
                if default_col:
                    col.tasks.update(column=default_col)
                col.delete()
        elif action == 'reorder':
            order_data = request.POST.get('order', '[]')
            try:
                orders = json.loads(order_data)
                for item in orders:
                    BoardColumn.objects.filter(id=item['id'], project=project).update(order=item['order'])
            except (json.JSONDecodeError, KeyError):
                pass
        return redirect('projects:manage-columns', project_id=project_id)
    columns = project.columns.all()
    form = BoardColumnForm()
    context = {'project': project, 'columns': columns, 'form': form}
    return render(request, 'projects/manage_columns.html', context)


@project_permission('manager')
def custom_fields_view(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            form = CustomFieldForm(request.POST)
            if form.is_valid():
                name = form.cleaned_data['name']
                if not CustomField.objects.filter(project=project, name=name).exists():
                    cf = form.save(commit=False)
                    cf.project = project
                    cf.save()
        elif action == 'delete':
            field_id = request.POST.get('field_id')
            CustomField.objects.filter(id=field_id, project=project).delete()
        return redirect('projects:custom-fields', project_id=project_id)
    fields = project.custom_fields.all()
    form = CustomFieldForm()
    context = {'project': project, 'fields': fields, 'form': form}
    return render(request, 'projects/custom_fields.html', context)


@login_required
def update_custom_field(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        field_id = request.POST.get('field_id')
        value = request.POST.get('value', '')
        field = get_object_or_404(CustomField, id=field_id, project=task.project)
        cfv, _ = CustomFieldValue.objects.get_or_create(task=task, field=field)
        cfv.value = value
        cfv.save()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok'})
    return redirect('projects:task-detail', task_id=task_id)


@login_required
def convert_subtask_to_task(request, subtask_id):
    subtask = get_object_or_404(SubTask, id=subtask_id)
    parent_task = subtask.task
    project = parent_task.project
    if request.method == 'POST':
        ensure_columns(project)
        col = project.columns.filter(column_type='todo').first()
        new_task = Task.objects.create(
            project=project,
            column=col,
            task_name=subtask.title,
            status='todo',
        )
        subtask.delete()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'task_id': new_task.id})
        return redirect('projects:task-detail', task_id=new_task.id)
    return redirect('projects:task-detail', task_id=parent_task.id)


@login_required
def add_dependency(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        depends_on_id = request.POST.get('depends_on')
        if depends_on_id:
            depends_on = get_object_or_404(Task, id=depends_on_id, project=task.project)
            if depends_on != task:
                TaskDependency.objects.get_or_create(task=task, depends_on=depends_on)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok'})
    return redirect('projects:task-detail', task_id=task_id)


@login_required
def remove_dependency(request, dep_id):
    dep = get_object_or_404(TaskDependency, id=dep_id)
    task_id = dep.task.id
    dep.delete()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok'})
    return redirect('projects:task-detail', task_id=task_id)


@login_required
def setup_recurring(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        form = RecurringConfigForm(request.POST)
        if form.is_valid():
            config, created = RecurringConfig.objects.get_or_create(task=task, defaults={
                'frequency': form.cleaned_data['frequency'],
                'next_run': form.cleaned_data['next_run'],
            })
            if not created:
                config.frequency = form.cleaned_data['frequency']
                config.next_run = form.cleaned_data['next_run']
                config.is_active = True
                config.save()
            task.is_recurring = True
            task.save(update_fields=['is_recurring'])
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok'})
    return redirect('projects:task-detail', task_id=task_id)


@project_permission('manager')
def email_invite(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        form = EmailInviteForm(request.POST)
        if form.is_valid():
            invitation = EmailInvitation.objects.create(
                project=project,
                email=form.cleaned_data['email'],
                invited_by=request.user,
                role=form.cleaned_data['role'],
            )
            invite_url = request.build_absolute_uri(f'/projects/invite/accept/{invitation.token}/')
            send_mail(
                f'Invitation to join "{project.name}"',
                f'{request.user.get_full_name() or request.user.username} invited you to join "{project.name}".\n\nClick here to accept: {invite_url}',
                settings.DEFAULT_FROM_EMAIL,
                [form.cleaned_data['email']],
                fail_silently=True,
            )
            return redirect('projects:project-detail', project_id=project_id)
    else:
        form = EmailInviteForm()
    invitations = project.invitations.all()
    context = {'project': project, 'form': form, 'invitations': invitations}
    return render(request, 'projects/email_invite.html', context)


def accept_invitation(request, token):
    invitation = get_object_or_404(EmailInvitation, token=token)
    if request.user.is_authenticated:
        ProjectMembership.objects.get_or_create(
            project=invitation.project,
            user=request.user,
            defaults={'role': invitation.role}
        )
        invitation.project.assign.add(request.user)
        invitation.accepted = True
        invitation.save()
        return redirect('projects:project-detail', project_id=invitation.project.id)
    return redirect(f'/login/?next=/projects/invite/accept/{token}/')


@login_required
def smart_filters(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    tasks = project.tasks.filter(parent__isnull=True)
    filter_type = request.GET.get('filter', '')
    saved_id = request.GET.get('saved')
    if saved_id:
        sf = get_object_or_404(SavedFilter, id=saved_id, user=request.user)
        fdata = sf.filter_json
        if fdata.get('status'):
            tasks = tasks.filter(column__column_type=fdata['status'])
        if fdata.get('priority'):
            tasks = tasks.filter(priority=fdata['priority'])
        if fdata.get('assignee'):
            tasks = tasks.filter(assign__id=fdata['assignee'])
        filter_type = sf.name
    elif filter_type == 'my_tasks':
        tasks = tasks.filter(assign=request.user)
    elif filter_type == 'in_progress':
        tasks = tasks.filter(column__column_type='doing')
    elif filter_type == 'overdue':
        tasks = tasks.filter(due_date__lt=timezone.now().date()).exclude(column__column_type='done')
    if request.method == 'POST' and request.POST.get('action') == 'save_filter':
        name = request.POST.get('filter_name', 'My Filter')
        filter_data = {
            'status': request.POST.get('f_status', ''),
            'priority': request.POST.get('f_priority', ''),
            'assignee': request.POST.get('f_assignee', ''),
        }
        SavedFilter.objects.create(user=request.user, project=project, name=name, filter_json=filter_data)
        return redirect('projects:filters', project_id=project_id)
    saved_filters = SavedFilter.objects.filter(user=request.user, project=project)
    columns = project.columns.all()
    members = project.memberships.select_related('user').all()
    context = {
        'project': project,
        'tasks': tasks,
        'current_filter': filter_type,
        'saved_filters': saved_filters,
        'columns': columns,
        'members': members,
    }
    return render(request, 'projects/filters.html', context)


@login_required
def delete_saved_filter(request, filter_id):
    sf = get_object_or_404(SavedFilter, id=filter_id, user=request.user)
    project_id = sf.project.id if sf.project else None
    sf.delete()
    if project_id:
        return redirect('projects:filters', project_id=project_id)
    return redirect('projects:projects')


@login_required
def manage_members(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            user_id = request.POST.get('user_id')
            role = request.POST.get('role', 'member')
            if user_id:
                user = get_object_or_404(User, id=user_id)
                ProjectMembership.objects.get_or_create(
                    project=project, user=user, defaults={'role': role}
                )
                project.assign.add(user)
        elif action == 'remove':
            user_id = request.POST.get('user_id')
            if user_id:
                ProjectMembership.objects.filter(project=project, user_id=user_id).delete()
                project.assign.remove(User.objects.get(id=user_id))
        elif action == 'change_role':
            user_id = request.POST.get('user_id')
            role = request.POST.get('role')
            if user_id and role:
                ProjectMembership.objects.filter(project=project, user_id=user_id).update(role=role)
        return redirect('projects:manage-members', project_id=project_id)
    members = project.memberships.select_related('user').all()
    all_users = User.objects.exclude(id__in=project.memberships.values_list('user_id', flat=True))
    context = {
        'project': project,
        'members': members,
        'all_users': all_users,
        'user_role': get_user_role(request.user, project),
    }
    return render(request, 'projects/manage_members.html', context)


@login_required
def notifications_api(request):
    notifications = request.user.notifications.all()[:20]
    data = [{
        'id': n.id,
        'message': n.message,
        'link': n.link,
        'type': n.notification_type,
        'is_read': n.is_read,
        'created_at': n.created_at.isoformat(),
    } for n in notifications]
    unread = request.user.notifications.filter(is_read=False).count()
    return JsonResponse({'notifications': data, 'unread_count': unread})


@login_required
def mark_notification_read(request, notification_id):
    if request.method == 'POST':
        Notification.objects.filter(id=notification_id, user=request.user).update(is_read=True)
    return JsonResponse({'status': 'ok'})


@login_required
def mark_all_read(request):
    if request.method == 'POST':
        request.user.notifications.filter(is_read=False).update(is_read=True)
    return JsonResponse({'status': 'ok'})


@login_required
def members_api(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    members = project.memberships.select_related('user').all()
    data = [{'id': m.user.id, 'username': m.user.username,
             'name': m.user.get_full_name() or m.user.username} for m in members]
    return JsonResponse({'members': data})


def _user_can_ai_suggest_task(user, project, task=None):
    """Same rules as creating/editing tasks: member+ on project; members only on assigned task."""
    role = get_user_role(user, project)
    if role is None:
        return False
    if role == 'viewer':
        return False
    if task is not None and role == 'member':
        if not task.assign.filter(id=user.id).exists():
            return False
    return True


@login_required
def ai_suggest_task(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    if not getattr(settings, 'OPENAI_API_KEY', '') or not getattr(settings, 'OPENAI_MODEL', ''):
        return JsonResponse(
            {'error': 'AI is not configured. Set OPENAI_API_KEY and OPENAI_MODEL (and OPENAI_API_BASE if needed).'},
            status=503,
        )
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)

    brief = (data.get('brief') or '').strip()
    project_id = data.get('project_id')
    task_id = data.get('task_id')

    if not brief:
        return JsonResponse({'error': 'brief is required'}, status=400)
    if len(brief) > 4000:
        return JsonResponse({'error': 'brief is too long'}, status=400)

    project = None
    task = None
    if task_id is not None and task_id != '':
        try:
            tid = int(task_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': 'invalid task_id'}, status=400)
        task = get_object_or_404(Task, id=tid)
        project = task.project
    elif project_id is not None and project_id != '':
        try:
            pid = int(project_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': 'invalid project_id'}, status=400)
        project = get_object_or_404(Project, id=pid)
    else:
        return JsonResponse({'error': 'project_id or task_id is required'}, status=400)

    if not _user_can_ai_suggest_task(request.user, project, task):
        return JsonResponse({'error': 'You do not have permission.'}, status=403)

    project_name = project.name if project else None
    try:
        result = suggest_task_fields(brief, project_name=project_name)
    except ValueError as e:
        return JsonResponse({'error': str(e)}, status=502)

    return JsonResponse(result)
