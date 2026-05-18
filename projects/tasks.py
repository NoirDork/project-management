from datetime import timedelta
from celery import shared_task
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth.models import User


@shared_task
def create_recurring_tasks():
    from .models import RecurringConfig, Task, BoardColumn
    today = timezone.now().date()
    configs = RecurringConfig.objects.filter(is_active=True, next_run__lte=today)
    for config in configs:
        original = config.task
        project = original.project
        col = project.columns.filter(column_type='todo').first()
        new_task = Task.objects.create(
            project=project,
            column=col,
            task_name=original.task_name,
            description=original.description,
            priority=original.priority,
            is_recurring=True,
        )
        for user in original.assign.all():
            new_task.assign.add(user)
        if config.frequency == 'daily':
            config.next_run = today + timedelta(days=1)
        elif config.frequency == 'weekly':
            config.next_run = today + timedelta(weeks=1)
        elif config.frequency == 'monthly':
            config.next_run = today + timedelta(days=30)
        config.save()


@shared_task
def send_daily_summary():
    from .models import Task
    today = timezone.now().date()
    users = User.objects.filter(is_active=True)
    for user in users:
        tasks = Task.objects.filter(assign=user, due_date=today).exclude(column__column_type='done')
        if not tasks.exists():
            continue
        task_list = '\n'.join([f'- {t.task_name} ({t.project.name})' for t in tasks])
        send_mail(
            'Your Tasks for Today',
            f'Hi {user.get_full_name() or user.username},\n\nHere are your tasks for today:\n\n{task_list}\n\nBest,\nWebNova',
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=True,
        )


@shared_task
def send_invitation_email(invitation_id, invite_url):
    from .models import EmailInvitation
    try:
        invitation = EmailInvitation.objects.get(id=invitation_id)
        send_mail(
            f'Invitation to join "{invitation.project.name}"',
            f'{invitation.invited_by.get_full_name() or invitation.invited_by.username} invited you to join "{invitation.project.name}".\n\nClick here: {invite_url}',
            settings.DEFAULT_FROM_EMAIL,
            [invitation.email],
            fail_silently=True,
        )
    except EmailInvitation.DoesNotExist:
        pass
