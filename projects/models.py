import os
import uuid
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils import timezone

PROJECT_STATUS = (
    ('1', 'Stuck'),
    ('2', 'Working'),
    ('3', 'Done'),
)

PRIORITY = (
    ('low', 'Low'),
    ('medium', 'Medium'),
    ('high', 'High'),
)

ROLE_CHOICES = (
    ('manager', 'Manager'),
    ('member', 'Member'),
    ('viewer', 'Viewer'),
)

FIELD_TYPES = (
    ('text', 'Text'),
    ('number', 'Number'),
    ('url', 'URL'),
    ('date', 'Date'),
)

RECURRENCE_CHOICES = (
    ('weekly', 'Weekly'),
    ('daily', 'Daily'),
    ('monthly', 'Monthly'),
)

NOTIFICATION_TYPES = (
    ('assigned', 'Task Assigned'),
    ('mentioned', 'Mentioned'),
    ('status_changed', 'Status Changed'),
    ('comment', 'New Comment'),
)


class Project(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField('shortcut', blank=True)
    assign = models.ManyToManyField(User, blank=True)
    efforts = models.DurationField(default='0:00:00')
    status = models.CharField(max_length=7, choices=PROJECT_STATUS, default='1')
    dead_line = models.DateField()
    company = models.ForeignKey('register.Company', on_delete=models.CASCADE)
    complete_per = models.FloatField(default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    description = models.TextField(blank=True)
    add_date = models.DateField(auto_now_add=True)
    upd_date = models.DateField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_role(self, user):
        membership = self.memberships.filter(user=user).first()
        return membership.role if membership else None

    def update_completion(self):
        tasks = self.tasks.all()
        total = tasks.count()
        if total > 0:
            done = tasks.filter(column__column_type='done').count()
            self.complete_per = round(done / total * 100, 1)
        else:
            self.complete_per = 0
        self.save(update_fields=['complete_per'])


class ProjectMembership(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='project_memberships')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='member')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('project', 'user')

    def __str__(self):
        return f'{self.user} - {self.project} ({self.role})'


class BoardColumn(models.Model):
    COLUMN_TYPES = (
        ('todo', 'To Do'),
        ('doing', 'In Progress'),
        ('done', 'Done'),
        ('custom', 'Custom'),
    )
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='columns')
    name = models.CharField(max_length=50)
    order = models.IntegerField(default=0)
    color = models.CharField(max_length=7, default='#6c757d')
    column_type = models.CharField(max_length=10, choices=COLUMN_TYPES, default='custom')

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f'{self.project.name} - {self.name}'


class Task(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    column = models.ForeignKey(BoardColumn, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    assign = models.ManyToManyField(User, blank=True)
    task_name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, default='todo')
    priority = models.CharField(max_length=10, choices=PRIORITY, default='medium')
    due_date = models.DateField(null=True, blank=True)
    order = models.IntegerField(default=0)
    is_recurring = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'created_at']

    def __str__(self):
        return self.task_name

    def get_all_children(self):
        children = list(self.children.all())
        result = []
        for child in children:
            result.append(child)
            result.extend(child.get_all_children())
        return result

    @property
    def depth(self):
        d = 0
        p = self.parent
        while p:
            d += 1
            p = p.parent
        return d


class TaskDependency(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='dependencies')
    depends_on = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='dependents')

    class Meta:
        unique_together = ('task', 'depends_on')

    def __str__(self):
        return f'{self.task} depends on {self.depends_on}'


class Comment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.author} - {self.task}'


class Mention(models.Model):
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='mentions')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mentions')

    class Meta:
        unique_together = ('comment', 'user')

    def __str__(self):
        return f'{self.user} mentioned in {self.comment}'


class TaskFile(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='task_files/')
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def filename(self):
        return os.path.basename(self.file.name)

    def extension(self):
        return os.path.splitext(self.file.name)[1].lower()

    def is_image(self):
        return self.extension() in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg']

    def is_pdf(self):
        return self.extension() == '.pdf'

    def is_previewable(self):
        return self.is_image() or self.is_pdf()

    def __str__(self):
        return self.filename()


class SubTask(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='subtasks')
    title = models.CharField(max_length=200)
    is_completed = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class RecurringConfig(models.Model):
    task = models.OneToOneField(Task, on_delete=models.CASCADE, related_name='recurring_config')
    frequency = models.CharField(max_length=10, choices=RECURRENCE_CHOICES, default='weekly')
    next_run = models.DateField()
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.task} - {self.frequency}'


class CustomField(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='custom_fields')
    name = models.CharField(max_length=100)
    field_type = models.CharField(max_length=10, choices=FIELD_TYPES, default='text')

    class Meta:
        unique_together = ('project', 'name')

    def __str__(self):
        return f'{self.project.name} - {self.name}'


class CustomFieldValue(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='custom_values')
    field = models.ForeignKey(CustomField, on_delete=models.CASCADE)
    value = models.TextField(blank=True)

    class Meta:
        unique_together = ('task', 'field')

    def __str__(self):
        return f'{self.field.name}: {self.value}'


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    message = models.CharField(max_length=500)
    link = models.CharField(max_length=500, blank=True)
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, default='assigned')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} - {self.message[:50]}'


class SavedFilter(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_filters')
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='saved_filters', null=True, blank=True)
    name = models.CharField(max_length=100)
    filter_json = models.JSONField(default=dict)

    def __str__(self):
        return f'{self.user} - {self.name}'


class EmailInvitation(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='invitations')
    email = models.EmailField()
    invited_by = models.ForeignKey(User, on_delete=models.CASCADE)
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='member')
    accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.email} -> {self.project.name}'
