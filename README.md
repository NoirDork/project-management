# WebNova - Project Management System

A production-ready project management system built with Django 4.2, featuring Kanban boards, Gantt charts, real-time notifications, and 25 integrated features.

## Features

### Phase 1 - Core Features
1. **Project Management** - Create / Edit / Delete projects, add members from existing users
2. **Task Management** - Title, description, assignee, due date, priority (Low/Medium/High color-coded)
3. **Kanban Board** - Drag & drop cards between columns (SortableJS), default columns: To Do / Doing / Done
4. **Comments** - Rich text comments with relative time display ("2 minutes ago", "3 hours ago")
5. **File Attachment** - Drag & drop upload, download, preview image/PDF in browser
6. **Subtask & Checklist** - Checkbox completion, state stored in DB
7. **List View** - Table format task view with sorting
8. **Search** - Search tasks by title
9. **Progress Report** - Count completed and incomplete tasks per project

### Phase 2 - Advanced Features
10. **Role-based Permission** - Manager (full access) / Member (edit assigned only) / Viewer (read-only)
11. **Email Invitation** - Send email to invite external users to join a project
12. **Custom Fields** - Admin can add dynamic fields (e.g. "Design Link", "Server IP") without code changes
13. **Recurring Tasks** - Weekly/daily/monthly auto-create next instance via Celery Beat
14. **Custom Columns** - Add new board columns dynamically, not fixed to 3
15. **@Mention** - Type @ to show member list, tagged user receives notification
16. **Rich Text Comment** - Bold, italic, code block, image embed (Quill.js)
17. **Nested Tasks** - Parent/child task tree structure with unlimited depth
18. **Convert Subtask to Task** - Promote a subtask into an independent task
19. **Gantt Chart** - Show task timeline and dependencies (Frappe Gantt)
20. **Calendar View** - Show tasks by due date in month/week/list view (FullCalendar)
21. **Smart Filters** - "My Tasks", "In Progress", "Overdue", save custom filter presets
22. **Real-time Notification** - WebSocket via Django Channels, notify on assign/mention/status change
23. **Daily Email Summary** - Celery Beat sends "Today's tasks" every morning
24. **Burndown Chart** - Remaining work vs time, ideal vs actual (Chart.js)
25. **Performance Analytics** - Who completed most tasks, who missed most deadlines (Chart.js)

## Tech Stack

| Layer        | Technology                                       |
|--------------|--------------------------------------------------|
| Backend      | Django 4.2.28, Django Channels 4.3.2, Celery 5.6.2 |
| Database     | SQLite (dev) / PostgreSQL (prod)                 |
| ASGI Server  | Daphne 4.2.1, Twisted 25.5.0                    |
| WebSocket    | Django Channels + InMemoryChannelLayer (dev) / Redis (prod) |
| Task Queue   | Celery 5.6.2 + django-celery-beat 2.9.0         |
| Frontend     | Bootstrap 4, jQuery, CoreUI                      |
| Drag & Drop  | SortableJS 1.15 (CDN)                            |
| Rich Text    | Quill.js 1.3 (CDN)                               |
| Charts       | Chart.js 4.4 (CDN)                               |
| Gantt        | Frappe Gantt 0.6 (CDN)                            |
| Calendar     | FullCalendar 5.11 (CDN)                           |
| Sanitizer    | bleach 6.3.0                                      |
| Image        | Pillow 10.4.0                                     |

## Project Structure

```
project-management-system/
  manage.py
  requirements.txt
  db.sqlite3
  manager/                    Django project config
    __init__.py                 Celery app init
    settings.py                 Settings (channels, celery, email)
    urls.py                     Root URL routing
    asgi.py                     ASGI entry point (WebSocket)
    celery.py                   Celery configuration
    wsgi.py                     WSGI entry point
  core/                       Core app (auth, dashboard)
    views.py                    Dashboard, login/logout, context processor
    urls.py                     Core URL routing
    templates/core/
      base.html                 Base template (navbar, sidebar, notifications, CDN libs)
      dashboard.html            Dashboard with analytics charts
      index.html                Home page
    static/core/
      css/estilo.css            Custom styles
      css/style.css             CoreUI styles
      js/app.js                 App JS
      vendors/js/               jQuery, Bootstrap, Popper, Pace
  projects/                   Projects app (main feature)
    models.py                   15 models (Project, Task, Comment, etc.)
    views.py                    35+ views (CRUD, Kanban, Gantt, Calendar, etc.)
    forms.py                    8 forms
    urls.py                     40+ URL patterns
    admin.py                    Admin registration for all models
    permissions.py              Role-based permission decorators
    consumers.py                WebSocket consumer for notifications
    routing.py                  WebSocket URL routing
    tasks.py                    Celery tasks (recurring, daily email, invite)
    templatetags/
      time_helpers.py           Relative time filter (timesince)
      project_tags.py           Permission template tags (can_manage, can_edit)
    templates/projects/
      kanban.html               Kanban board (drag & drop)
      task_detail.html          Task detail (comments, files, subtasks, custom fields)
      task_list.html            List view (table format)
      task_edit.html            Task edit form
      project_detail.html       Project overview
      project_edit.html         Project edit form
      project_confirm_delete.html  Project delete confirmation
      projects.html             Project list
      new_project.html          New project form
      new_task.html             New task form
      gantt.html                Gantt chart (Frappe Gantt)
      calendar.html             Calendar view (FullCalendar)
      burndown.html             Burndown chart (Chart.js)
      analytics.html            Performance analytics (Chart.js)
      progress_report.html      Progress report
      manage_columns.html       Custom columns management
      custom_fields.html        Custom fields management
      filters.html              Smart filters
      email_invite.html         Email invitation
      manage_members.html       Member & role management
      search.html               Search results
  register/                   User registration & profile
    models.py                   Company, UserProfile, Invite
    views.py                    Register, profile, friends
    forms.py                    Registration forms
    templates/register/
      login.html                Standalone login page
      reg_form.html             Registration form
      profile.html              User profile
      users.html                User list
      user.html                 User detail
      friends.html              Friends list
      invites.html              Invites
      new_company.html          Company creation
```

## Setup & Run

### Quick Start

```bash
# 1. Create virtual environment
python -m venv venv

# 2. Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run migrations
python manage.py makemigrations
python manage.py migrate

# 5. Create admin user
python manage.py createsuperuser

# 6. Start development server
python manage.py runserver
```

### Background Tasks (Optional)

```bash
# Start Celery worker (for async tasks: email, recurring tasks)
celery -A manager worker -l info

# Start Celery Beat (for scheduled tasks: daily summary, recurring tasks)
celery -A manager beat -l info
```

### Default Test Accounts

| Username | Password  | Role    |
|----------|-----------|---------|
| admin    | admin123  | Admin   |

Use Django admin at `/admin/` to manage users and data.

## Roles & Permissions

| Action           | Manager | Member          | Viewer |
|------------------|---------|-----------------|--------|
| View project     | Yes     | Yes             | Yes    |
| Create task      | Yes     | Yes             | No     |
| Edit task        | All     | Assigned only   | No     |
| Delete task      | Yes     | No              | No     |
| Manage members   | Yes     | No              | No     |
| Manage columns   | Yes     | No              | No     |
| Custom fields    | Yes     | No              | No     |
| Email invite     | Yes     | No              | No     |

## Database Models

| Model              | Description                              |
|--------------------|------------------------------------------|
| Project            | Project with members, deadline, status   |
| ProjectMembership  | User role in a project (manager/member/viewer) |
| BoardColumn        | Kanban columns (customizable per project)|
| Task               | Task with priority, assignee, nesting    |
| TaskDependency     | Gantt chart dependencies (A depends on B)|
| Comment            | Rich text comments on tasks (Quill.js)   |
| Mention            | @mention tracking in comments            |
| TaskFile           | File attachments with image/PDF preview  |
| SubTask            | Checklist items with completion state    |
| RecurringConfig    | Recurring task schedule (daily/weekly/monthly) |
| CustomField        | Dynamic field definitions per project    |
| CustomFieldValue   | Dynamic field values per task            |
| Notification       | Real-time + stored notifications         |
| SavedFilter        | User-saved filter presets                |
| EmailInvitation    | Email-based project invitations          |

## Environment Variables

| Variable              | Default            | Description                    |
|-----------------------|--------------------|--------------------------------|
| CELERY_BROKER_URL     | memory://          | Celery broker (use redis:// in prod) |
| DJANGO_SETTINGS_MODULE| manager.settings   | Django settings module         |
| SECRET_KEY            | (in settings.py)   | Django secret key              |

## Frontend Libraries (CDN)

All frontend libraries are loaded via CDN in `base.html`:
- **SortableJS 1.15** - Kanban drag & drop
- **Chart.js 4.4** - Burndown & analytics charts
- **Quill.js 1.3** - Rich text editor for comments
- **FullCalendar 5.11** - Calendar view
- **Frappe Gantt 0.6** - Gantt chart
- **Font Awesome 5** - Icons

## License

MIT
