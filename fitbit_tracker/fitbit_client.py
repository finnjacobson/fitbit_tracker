import base64
import hashlib
import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


# ---------- PKCE Helpers ----------

def generate_pkce_pair():
    """Generate a PKCE code_verifier and code_challenge (S256)."""
    code_verifier = secrets.token_urlsafe(64)[:128]
    digest = hashlib.sha256(code_verifier.encode('ascii')).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')
    return code_verifier, code_challenge


def build_auth_url(state, code_challenge):
    """Return the Fitbit authorization URL with all required parameters."""
    params = {
        'response_type': 'code',
        'client_id': settings.FITBIT_CLIENT_ID,
        'redirect_uri': settings.FITBIT_REDIRECT_URI,
        'scope': settings.FITBIT_SCOPES,
        'state': state,
        'code_challenge': code_challenge,
        'code_challenge_method': 'S256',
    }
    return f'{settings.FITBIT_AUTH_URL}?{urlencode(params)}'


# ---------- Token Exchange ----------

def _basic_auth_header():
    """Return the Basic auth header value for server-type apps."""
    credentials = f'{settings.FITBIT_CLIENT_ID}:{settings.FITBIT_CLIENT_SECRET}'
    encoded = base64.b64encode(credentials.encode()).decode()
    return f'Basic {encoded}'


def exchange_code_for_tokens(authorization_code, code_verifier):
    """Exchange an authorization code + PKCE verifier for tokens.

    Returns dict with: access_token, refresh_token, expires_in, user_id.
    Raises requests.HTTPError on failure.
    """
    resp = requests.post(
        settings.FITBIT_TOKEN_URL,
        headers={
            'Authorization': _basic_auth_header(),
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        data={
            'grant_type': 'authorization_code',
            'code': authorization_code,
            'redirect_uri': settings.FITBIT_REDIRECT_URI,
            'code_verifier': code_verifier,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def refresh_access_token(current_refresh_token):
    """Use a refresh token to obtain a new access/refresh token pair.

    Fitbit refresh tokens are single-use; the response includes a NEW
    refresh token that must replace the old one.

    Returns dict with: access_token, refresh_token, expires_in, user_id.
    Raises requests.HTTPError on failure.
    """
    resp = requests.post(
        settings.FITBIT_TOKEN_URL,
        headers={
            'Authorization': _basic_auth_header(),
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        data={
            'grant_type': 'refresh_token',
            'refresh_token': current_refresh_token,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


# ---------- Token Refresh Utility ----------

def ensure_valid_token(employee):
    """Refresh the employee's token if it expires within 1 hour.

    Mutates and saves the Employee instance.
    Returns the valid access_token string.
    """
    if not employee.token_needs_refresh:
        return employee.access_token

    logger.info('Refreshing token for employee %s', employee.pk)
    token_data = refresh_access_token(employee.refresh_token)
    employee.access_token = token_data['access_token']
    employee.refresh_token = token_data['refresh_token']
    employee.token_expires_at = timezone.now() + timedelta(
        seconds=token_data['expires_in']
    )
    employee.save(update_fields=[
        '_access_token', '_refresh_token', 'token_expires_at', 'updated_at',
    ])
    return employee.access_token


# ---------- API Data Fetchers ----------

def _api_get(access_token, path):
    """Make an authenticated GET request to the Fitbit API."""
    url = f'{settings.FITBIT_API_BASE}{path}'
    resp = requests.get(
        url,
        headers={'Authorization': f'Bearer {access_token}'},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def fetch_daily_activity(access_token, date_str):
    """GET /1/user/-/activities/date/{date}.json

    Returns the summary dict with steps, distances, calories, active minutes.
    """
    data = _api_get(access_token, f'/1/user/-/activities/date/{date_str}.json')
    return data.get('summary', {})


def fetch_sleep(access_token, date_str):
    """GET /1.2/user/-/sleep/date/{date}.json

    Returns (total_minutes_asleep, sleep_efficiency).
    Efficiency is computed as totalMinutesAsleep / totalTimeInBed * 100.
    """
    data = _api_get(access_token, f'/1.2/user/-/sleep/date/{date_str}.json')
    summary = data.get('summary', {})
    total_minutes = summary.get('totalMinutesAsleep', 0)
    total_in_bed = summary.get('totalTimeInBed', 0)

    if total_in_bed > 0:
        efficiency = round(total_minutes / total_in_bed * 100)
    else:
        efficiency = 0

    return total_minutes, efficiency


def fetch_heart_rate(access_token, date_str):
    """GET /1/user/-/activities/heart/date/{date}/1d.json

    Returns the resting heart rate (int) or None if unavailable.
    """
    data = _api_get(access_token, f'/1/user/-/activities/heart/date/{date_str}/1d.json')
    hr_list = data.get('activities-heart', [])
    if hr_list:
        value = hr_list[0].get('value', {})
        return value.get('restingHeartRate')
    return None
