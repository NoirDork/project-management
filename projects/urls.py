from django.urls import path
from . import views

app_name = 'projects'

urlpatterns = [
    path('', views.projects, name='projects'),
    path('new-project/', views.new_project, name='new-project'),
    path('new-task/', views.new_task, name='new-task'),
    path('search/', views.search_tasks, name='search'),

    path('<int:project_id>/', views.project_detail, name='project-detail'),
    path('<int:project_id>/edit/', views.project_edit, name='project-edit'),
    path('<int:project_id>/delete/', views.project_delete, name='project-delete'),
    path('<int:project_id>/kanban/', views.kanban_board, name='kanban'),
    path('<int:project_id>/list/', views.task_list, name='task-list'),
    path('<int:project_id>/report/', views.progress_report, name='progress-report'),
    path('<int:project_id>/gantt/', views.gantt_view, name='gantt'),
    path('<int:project_id>/calendar/', views.calendar_view, name='calendar'),
    path('<int:project_id>/burndown/', views.burndown_view, name='burndown'),
    path('<int:project_id>/analytics/', views.analytics_view, name='analytics'),
    path('<int:project_id>/columns/', views.manage_columns, name='manage-columns'),
    path('<int:project_id>/custom-fields/', views.custom_fields_view, name='custom-fields'),
    path('<int:project_id>/filters/', views.smart_filters, name='filters'),
    path('<int:project_id>/invite/', views.email_invite, name='email-invite'),
    path('<int:project_id>/members/', views.manage_members, name='manage-members'),
    path('<int:project_id>/members/api/', views.members_api, name='members-api'),

    path('task/<int:task_id>/', views.task_detail, name='task-detail'),
    path('task/<int:task_id>/edit/', views.task_edit, name='task-edit'),
    path('task/<int:task_id>/delete/', views.task_delete, name='task-delete'),
    path('task/<int:task_id>/status/', views.task_update_status, name='task-update-status'),
    path('task/<int:task_id>/comment/', views.add_comment, name='add-comment'),
    path('task/<int:task_id>/upload/', views.upload_file, name='upload-file'),
    path('task/<int:task_id>/subtask/', views.add_subtask, name='add-subtask'),
    path('task/<int:task_id>/custom-field/', views.update_custom_field, name='update-custom-field'),
    path('task/<int:task_id>/dependency/', views.add_dependency, name='add-dependency'),
    path('task/<int:task_id>/recurring/', views.setup_recurring, name='setup-recurring'),

    path('subtask/<int:subtask_id>/toggle/', views.toggle_subtask, name='toggle-subtask'),
    path('subtask/<int:subtask_id>/convert/', views.convert_subtask_to_task, name='convert-subtask'),

    path('file/<int:file_id>/download/', views.download_file, name='download-file'),
    path('file/<int:file_id>/preview/', views.preview_file, name='preview-file'),

    path('dependency/<int:dep_id>/remove/', views.remove_dependency, name='remove-dependency'),
    path('filter/<int:filter_id>/delete/', views.delete_saved_filter, name='delete-filter'),

    path('invite/accept/<uuid:token>/', views.accept_invitation, name='accept-invitation'),

    path('api/ai/suggest-task/', views.ai_suggest_task, name='ai-suggest-task'),
    path('api/notifications/', views.notifications_api, name='notifications-api'),
    path('api/notifications/<int:notification_id>/read/', views.mark_notification_read, name='mark-notification-read'),
    path('api/notifications/read-all/', views.mark_all_read, name='mark-all-read'),
]
