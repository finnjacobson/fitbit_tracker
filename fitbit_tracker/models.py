from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from cryptography.fernet import Fernet


class Employee(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='employee_profile',
    )

    # Fitbit OAuth fields (encrypted at rest)
    fitbit_user_id = models.CharField(
        max_length=50, blank=True, default='', db_index=True,
    )
    _access_token = models.TextField(
        db_column='access_token', blank=True, default='',
    )
    _refresh_token = models.TextField(
        db_column='refresh_token', blank=True, default='',
    )
    token_expires_at = models.DateTimeField(null=True, blank=True)

    is_active = models.BooleanField(
        default=True,
        help_text='Whether to include this employee in sync jobs.',
    )
    last_sync_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__last_name', 'user__first_name']

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.fitbit_user_id or 'unlinked'})"

    # --- Token encryption helpers ---

    @staticmethod
    def _get_fernet():
        return Fernet(settings.FITBIT_TOKEN_ENCRYPTION_KEY.encode())

    @property
    def access_token(self):
        if not self._access_token:
            return ''
        return self._get_fernet().decrypt(self._access_token.encode()).decode()

    @access_token.setter
    def access_token(self, value):
        if value:
            self._access_token = self._get_fernet().encrypt(value.encode()).decode()
        else:
            self._access_token = ''

    @property
    def refresh_token(self):
        if not self._refresh_token:
            return ''
        return self._get_fernet().decrypt(self._refresh_token.encode()).decode()

    @refresh_token.setter
    def refresh_token(self, value):
        if value:
            self._refresh_token = self._get_fernet().encrypt(value.encode()).decode()
        else:
            self._refresh_token = ''

    @property
    def is_fitbit_linked(self):
        return bool(self.fitbit_user_id and self._access_token)

    @property
    def token_needs_refresh(self):
        """True if token expires within the next hour."""
        if not self.token_expires_at:
            return True
        return timezone.now() >= self.token_expires_at - timedelta(hours=1)


class DailyMetrics(models.Model):
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='daily_metrics',
    )
    date = models.DateField()

    # Activity
    steps = models.PositiveIntegerField(default=0)
    distance_km = models.DecimalField(
        max_digits=6, decimal_places=2, default=0,
    )
    calories_burned = models.PositiveIntegerField(default=0)

    # Active minutes breakdown
    active_minutes_light = models.PositiveIntegerField(default=0)
    active_minutes_fair = models.PositiveIntegerField(default=0)
    active_minutes_very = models.PositiveIntegerField(default=0)

    # Sleep
    sleep_duration_minutes = models.PositiveIntegerField(default=0)
    sleep_efficiency = models.PositiveSmallIntegerField(
        default=0,
        help_text='Sleep efficiency percentage (0-100).',
    )

    # Heart rate
    resting_heart_rate = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text='Resting heart rate in bpm. Null if no HR data.',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Daily metrics'
        unique_together = [['employee', 'date']]
        ordering = ['-date', 'employee']
        indexes = [
            models.Index(fields=['date']),
            models.Index(fields=['employee', 'date']),
        ]

    def __str__(self):
        return f"{self.employee} - {self.date}"

    @property
    def total_active_minutes(self):
        return (
            self.active_minutes_light
            + self.active_minutes_fair
            + self.active_minutes_very
        )
