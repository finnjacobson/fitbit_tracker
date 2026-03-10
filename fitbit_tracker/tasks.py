import logging
from datetime import date, timedelta

from celery import shared_task
from django.utils import timezone

from .fitbit_client import (
    ensure_valid_token,
    fetch_daily_activity,
    fetch_heart_rate,
    fetch_sleep,
)
from .models import DailyMetrics, Employee

logger = logging.getLogger(__name__)

MILES_TO_KM = 1.60934


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def sync_employee(self, employee_id):
    """Sync a single employee's Fitbit data for today and yesterday."""
    try:
        employee = Employee.objects.get(pk=employee_id, is_active=True)
    except Employee.DoesNotExist:
        logger.warning('Employee %s not found or inactive, skipping.', employee_id)
        return

    if not employee.is_fitbit_linked:
        logger.info('Employee %s has no Fitbit link, skipping.', employee_id)
        return

    # Refresh token if needed
    try:
        access_token = ensure_valid_token(employee)
    except Exception:
        logger.exception('Token refresh failed for employee %s.', employee_id)
        raise self.retry()

    # Sync today and yesterday (yesterday's data may finalize overnight)
    today = date.today()
    dates_to_sync = [today, today - timedelta(days=1)]

    for sync_date in dates_to_sync:
        date_str = sync_date.isoformat()
        try:
            _sync_single_date(employee, access_token, sync_date, date_str)
        except Exception:
            logger.exception(
                'Failed to sync employee %s for %s', employee_id, date_str,
            )

    employee.last_sync_at = timezone.now()
    employee.save(update_fields=['last_sync_at', 'updated_at'])


def _sync_single_date(employee, access_token, sync_date, date_str):
    """Fetch all metrics for one date and upsert into DailyMetrics."""
    # Activity
    activity = fetch_daily_activity(access_token, date_str)
    steps = activity.get('steps', 0)
    calories = activity.get('caloriesOut', 0)
    light_min = activity.get('lightlyActiveMinutes', 0)
    fair_min = activity.get('fairlyActiveMinutes', 0)
    very_min = activity.get('veryActiveMinutes', 0)

    # Distance: extract total from distances array, convert miles -> km
    distances = activity.get('distances', [])
    total_distance_miles = 0
    for d in distances:
        if d.get('activity') == 'total':
            total_distance_miles = d.get('distance', 0)
            break
    distance_km = round(total_distance_miles * MILES_TO_KM, 2)

    # Sleep
    sleep_minutes, sleep_efficiency = fetch_sleep(access_token, date_str)

    # Heart rate
    resting_hr = fetch_heart_rate(access_token, date_str)

    # Upsert
    DailyMetrics.objects.update_or_create(
        employee=employee,
        date=sync_date,
        defaults={
            'steps': steps,
            'distance_km': distance_km,
            'calories_burned': calories,
            'active_minutes_light': light_min,
            'active_minutes_fair': fair_min,
            'active_minutes_very': very_min,
            'sleep_duration_minutes': sleep_minutes,
            'sleep_efficiency': sleep_efficiency,
            'resting_heart_rate': resting_hr,
        },
    )

    logger.info(
        'Synced employee %s for %s: %d steps, %d sleep min, HR=%s',
        employee.pk, date_str, steps, sleep_minutes, resting_hr,
    )


@shared_task
def sync_all_employees():
    """Fan out sync tasks for all active, linked employees.

    Scheduled by Celery Beat every 4 hours.
    """
    employee_ids = Employee.objects.filter(
        is_active=True,
    ).exclude(
        fitbit_user_id='',
    ).values_list('pk', flat=True)

    count = 0
    for emp_id in employee_ids:
        sync_employee.delay(emp_id)
        count += 1

    logger.info('Dispatched sync tasks for %d employees.', count)
