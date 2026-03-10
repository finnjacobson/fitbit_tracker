from django.contrib import admin

from .models import DailyMetrics, Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = [
        'user',
        'fitbit_user_id',
        'is_fitbit_linked',
        'is_active',
        'last_sync_at',
    ]
    list_filter = ['is_active']
    search_fields = [
        'user__first_name',
        'user__last_name',
        'user__email',
        'fitbit_user_id',
    ]
    readonly_fields = [
        'fitbit_user_id',
        'token_expires_at',
        'last_sync_at',
        'created_at',
        'updated_at',
    ]
    exclude = ['_access_token', '_refresh_token']


@admin.register(DailyMetrics)
class DailyMetricsAdmin(admin.ModelAdmin):
    list_display = [
        'employee',
        'date',
        'steps',
        'distance_km',
        'calories_burned',
        'sleep_duration_minutes',
        'sleep_efficiency',
        'resting_heart_rate',
        'total_active_minutes',
    ]
    list_filter = ['date']
    search_fields = [
        'employee__user__first_name',
        'employee__user__last_name',
    ]
    date_hierarchy = 'date'
    readonly_fields = ['created_at', 'updated_at']
    list_per_page = 50

    @admin.display(description='Total Active Min')
    def total_active_minutes(self, obj):
        return obj.total_active_minutes
