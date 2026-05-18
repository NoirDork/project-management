from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import logout, login
from django.urls import reverse
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.db.models import Count, Q
from register.models import Company, UserProfile
from projects.models import Project, Task


def index(request):
    return render(request, 'core/index.html')


def dashboard(request):
    users = User.objects.all()
    companies = Company.objects.all()
    projects = Project.objects.all()
    tasks = Task.objects.all()
    total_tasks = tasks.count()
    done_count = tasks.filter(column__column_type='done').count()
    incomplete_count = total_tasks - done_count
    task_percentage = (done_count / total_tasks * 100) if total_tasks > 0 else 0

    overdue_count = tasks.filter(
        due_date__lt=timezone.now().date()
    ).exclude(column__column_type='done').count()

    top_members = []
    if request.user.is_authenticated:
        member_data = User.objects.annotate(
            completed=Count('task', filter=Q(task__column__column_type='done')),
            total_assigned=Count('task'),
        ).order_by('-completed')[:5]
        for m in member_data:
            overdue = Task.objects.filter(
                assign=m, due_date__lt=timezone.now().date()
            ).exclude(column__column_type='done').count()
            top_members.append({
                'user': m,
                'completed': m.completed,
                'assigned': m.total_assigned,
                'overdue': overdue,
            })

    # Chart payload: member bar chart when logged in; otherwise summary doughnut (done vs incomplete).
    if request.user.is_authenticated and top_members:
        chart_payload = {
            'kind': 'members',
            'members': [
                {
                    'name': (row['user'].get_full_name() or row['user'].username or '').strip(),
                    'completed': row['completed'],
                    'overdue': row['overdue'],
                    'assigned': row['assigned'],
                }
                for row in top_members
            ],
        }
    else:
        chart_payload = {
            'kind': 'summary',
            'done': done_count,
            'incomplete': incomplete_count,
        }

    context = {
        'users': users,
        'companies': companies,
        'projects': projects,
        'tasks': tasks,
        'done_count': done_count,
        'incomplete_count': incomplete_count,
        'task_percentage': task_percentage,
        'overdue_count': overdue_count,
        'top_members': top_members,
        'chart_payload': chart_payload,
    }
    return render(request, 'core/dashboard.html', context)


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            next_url = request.GET.get('next', '/')
            return redirect(next_url)
        else:
            return render(request, 'register/login.html', {'login_form': form})
    else:
        form = AuthenticationForm()
    return render(request, 'register/login.html', {'login_form': form})


def logout_view(request):
    logout(request)
    return HttpResponseRedirect(reverse('core:index'))


def context(request):
    users = User.objects.all()
    users_prof = UserProfile.objects.all()
    if request.user.is_authenticated:
        try:
            users_prof = UserProfile.objects.exclude(
                id=request.user.userprofile_set.values_list()[0][0])
            user_id = request.user.userprofile_set.values_list()[0][0]
            logged_user = UserProfile.objects.get(id=user_id)
            friends = logged_user.friends.all()
            unread_notif = request.user.notifications.filter(is_read=False).count()
            return {
                'users': users,
                'users_prof': users_prof,
                'logged_user': logged_user,
                'friends': friends,
                'unread_notif': unread_notif,
            }
        except Exception:
            return {'users': users, 'users_prof': users_prof}
    return {'users': users, 'users_prof': users_prof}
