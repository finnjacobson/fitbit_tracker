from django.contrib import admin

from .models import ClassType, Course, Student, TrainingClass


@admin.register(ClassType)
class ClassTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'updated_at']
    search_fields = ['name']


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['training_type', 'inperson_required', 'governing_body', 'classes_count']
    search_fields = ['training_type__name']


@admin.register(TrainingClass)
class TrainingClassAdmin(admin.ModelAdmin):
    list_display = ['date', 'course', 'association', 'instructor', 'location', 'students_count']
    list_filter = ['course', 'date']
    search_fields = ['course__training_type__name', 'instructor', 'location']
    ordering = ['-date']


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['employee', 'course', 'training_class', 'test_score', 'verified', 'updated_at']
    list_filter = ['course', 'verified']
    search_fields = ['employee', 'course__training_type__name']
    ordering = ['-updated_at']
