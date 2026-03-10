import logging
import secrets
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import render
from django.utils import timezone

from .fitbit_client import (
    build_auth_url,
    exchange_code_for_tokens,
    generate_pkce_pair,
)
from .models import Employee

logger = logging.getLogger(__name__)


@login_required
def fitbit_connect(request):
    """Initiate the Fitbit OAuth 2.0 Authorization Code flow with PKCE."""
    code_verifier, code_challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(32)

    request.session['fitbit_pkce_verifier'] = code_verifier
    request.session['fitbit_oauth_state'] = state

    auth_url = build_auth_url(state, code_challenge)
    return HttpResponseRedirect(auth_url)


@login_required
def fitbit_callback(request):
    """Handle the redirect back from Fitbit after user authorization."""
    # Validate anti-CSRF state
    returned_state = request.GET.get('state', '')
    expected_state = request.session.pop('fitbit_oauth_state', '')
    if not returned_state or returned_state != expected_state:
        logger.warning('OAuth state mismatch for user %s', request.user.pk)
        return HttpResponseBadRequest('Invalid OAuth state parameter.')

    # Check for error response
    error = request.GET.get('error')
    if error:
        logger.warning('Fitbit OAuth error for user %s: %s', request.user.pk, error)
        return HttpResponseBadRequest(f'Fitbit authorization error: {error}')

    authorization_code = request.GET.get('code', '')
    if not authorization_code:
        return HttpResponseBadRequest('Missing authorization code.')

    code_verifier = request.session.pop('fitbit_pkce_verifier', '')
    if not code_verifier:
        return HttpResponseBadRequest('Missing PKCE verifier. Please restart the flow.')

    # Exchange code for tokens
    try:
        token_data = exchange_code_for_tokens(authorization_code, code_verifier)
    except Exception:
        logger.exception('Token exchange failed for user %s', request.user.pk)
        return HttpResponseBadRequest('Failed to obtain tokens from Fitbit.')

    # Store tokens on Employee record
    employee, _created = Employee.objects.get_or_create(user=request.user)
    employee.fitbit_user_id = token_data['user_id']
    employee.access_token = token_data['access_token']
    employee.refresh_token = token_data['refresh_token']
    employee.token_expires_at = timezone.now() + timedelta(
        seconds=token_data['expires_in']
    )
    employee.save()

    logger.info(
        'Fitbit account linked for user %s (fitbit_user_id=%s)',
        request.user.pk, token_data['user_id'],
    )
    return HttpResponseRedirect('/fitbit/dashboard/')


@login_required
def dashboard(request):
    """Simple dashboard showing the current user's recent metrics."""
    try:
        employee = request.user.employee_profile
    except Employee.DoesNotExist:
        employee = None

    metrics = []
    if employee:
        metrics = employee.daily_metrics.order_by('-date')[:30]

    return render(request, 'fitbit_tracker/dashboard.html', {
        'employee': employee,
        'metrics': metrics,
    })
