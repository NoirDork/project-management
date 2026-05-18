from django.contrib import admin
from .models import (
    Project, Task, Comment, TaskFile, SubTask, BoardColumn,
    ProjectMembership, TaskDependency, RecurringConfig, CustomField,
    CustomFieldValue, Notification, Mention, SavedFilter, EmailInvitation,
)


class ProjectAdmin(admin.ModelAdmin):
    raw_id_fields = ('company',)
    list_display = ['name', 'company', 'status', 'dead_line', 'complete_per']
    list_filter = ['status', 'company']
    search_fields = ['name']
    prepopulated_fields = {'slug': ('name',)}


class TaskAdmin(admin.ModelAdmin):
    list_display = ['task_name', 'project', 'column', 'priority', 'due_date', 'is_recurring']
    list_filter = ['project', 'priority', 'is_recurring']
    search_fields = ['task_name']
    raw_id_fields = ('project', 'column', 'parent')


class CommentAdmin(admin.ModelAdmin):
    list_display = ['task', 'author', 'created_at']
    list_filter = ['task']


class TaskFileAdmin(admin.ModelAdmin):
    list_display = ['task', 'uploaded_by', 'uploaded_at']
    list_filter = ['task']


class SubTaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'task', 'is_completed']
    list_filter = ['is_completed']


class BoardColumnAdmin(admin.ModelAdmin):
    list_display = ['name', 'project', 'order', 'column_type', 'color']
    list_filter = ['project', 'column_type']


class ProjectMembershipAdmin(admin.ModelAdmin):
    list_display = ['user', 'project', 'role', 'joined_at']
    list_filter = ['role', 'project']


class TaskDependencyAdmin(admin.ModelAdmin):
    list_display = ['task', 'depends_on']
    raw_id_fields = ('task', 'depends_on')


class RecurringConfigAdmin(admin.ModelAdmin):
    list_display = ['task', 'frequency', 'next_run', 'is_active']
    list_filter = ['frequency', 'is_active']


class CustomFieldAdmin(admin.ModelAdmin):
    list_display = ['name', 'project', 'field_type']
    list_filter = ['project', 'field_type']


class CustomFieldValueAdmin(admin.ModelAdmin):
    list_display = ['task', 'field', 'value']
    raw_id_fields = ('task', 'field')


class NotificationAdmin(admin.ModelAdmin):
    list_display = ['user', 'message', 'notification_type', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read']


class MentionAdmin(admin.ModelAdmin):
    list_display = ['comment', 'user']


class SavedFilterAdmin(admin.ModelAdmin):
    list_display = ['user', 'project', 'name']
    list_filter = ['project']


class EmailInvitationAdmin(admin.ModelAdmin):
    list_display = ['email', 'project', 'role', 'accepted', 'created_at']
    list_filter = ['accepted', 'role']


admin.site.register(Project, ProjectAdmin)
admin.site.register(Task, TaskAdmin)
admin.site.register(Comment, CommentAdmin)
admin.site.register(TaskFile, TaskFileAdmin)
admin.site.register(SubTask, SubTaskAdmin)
admin.site.register(BoardColumn, BoardColumnAdmin)
admin.site.register(ProjectMembership, ProjectMembershipAdmin)
admin.site.register(TaskDependency, TaskDependencyAdmin)
admin.site.register(RecurringConfig, RecurringConfigAdmin)
admin.site.register(CustomField, CustomFieldAdmin)
admin.site.register(CustomFieldValue, CustomFieldValueAdmin)
admin.site.register(Notification, NotificationAdmin)
admin.site.register(Mention, MentionAdmin)
admin.site.register(SavedFilter, SavedFilterAdmin)
admin.site.register(EmailInvitation, EmailInvitationAdmin)
