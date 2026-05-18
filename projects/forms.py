from django import forms
from django.utils.text import slugify
from .models import (
    Task, Project, Comment, SubTask, BoardColumn, CustomField,
    EmailInvitation, SavedFilter, RecurringConfig, ROLE_CHOICES,
    PRIORITY, PROJECT_STATUS, RECURRENCE_CHOICES, FIELD_TYPES,
)
from register.models import Company
from django.contrib.auth.models import User


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'assign', 'efforts', 'status', 'dead_line', 'company', 'complete_per', 'description']

    def save(self, commit=True):
        project = super().save(commit=False)
        project.slug = slugify(str(self.cleaned_data['name']))
        if commit:
            project.save()
            self.save_m2m()
        return project

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Project Name'})
        self.fields['assign'].widget.attrs.update({'class': 'form-control'})
        self.fields['efforts'].widget.attrs.update({'class': 'form-control', 'placeholder': 'e.g. 7 00:00:00'})
        self.fields['status'].widget.attrs.update({'class': 'form-control'})
        self.fields['dead_line'].widget.attrs.update({'class': 'form-control', 'placeholder': 'YYYY-MM-DD', 'type': 'date'})
        self.fields['company'].widget.attrs.update({'class': 'form-control'})
        self.fields['complete_per'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Complete %'})
        self.fields['description'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Project description...', 'rows': 3})


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['project', 'task_name', 'description', 'assign', 'priority', 'due_date']

    def __init__(self, *args, **kwargs):
        project = kwargs.pop('project', None)
        super().__init__(*args, **kwargs)
        self.fields['project'].widget.attrs.update({'class': 'form-control'})
        self.fields['task_name'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Task name'})
        self.fields['description'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Task description...', 'rows': 3})
        self.fields['assign'].widget.attrs.update({'class': 'form-control'})
        self.fields['priority'].widget.attrs.update({'class': 'form-control'})
        self.fields['due_date'].widget.attrs.update({'class': 'form-control', 'type': 'date'})
        if project:
            self.fields['project'].initial = project
            self.fields['project'].widget = forms.HiddenInput()


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['content']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['content'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Write a comment...', 'rows': 2})


class SubTaskForm(forms.ModelForm):
    class Meta:
        model = SubTask
        fields = ['title']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['title'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Subtask title'})


class BoardColumnForm(forms.ModelForm):
    class Meta:
        model = BoardColumn
        fields = ['name', 'color']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Column name'})
        self.fields['color'].widget.attrs.update({'class': 'form-control', 'type': 'color'})


class CustomFieldForm(forms.ModelForm):
    class Meta:
        model = CustomField
        fields = ['name', 'field_type']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Field name'})
        self.fields['field_type'].widget.attrs.update({'class': 'form-control'})


class EmailInviteForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'email@example.com'}))
    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.Select(attrs={'class': 'form-control'}))


class SavedFilterForm(forms.ModelForm):
    class Meta:
        model = SavedFilter
        fields = ['name']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Filter name'})


class RecurringConfigForm(forms.Form):
    frequency = forms.ChoiceField(choices=RECURRENCE_CHOICES, widget=forms.Select(attrs={'class': 'form-control'}))
    next_run = forms.DateField(widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))
