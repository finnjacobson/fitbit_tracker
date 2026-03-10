# Fitbit Developer App Setup

## 1. Create a Fitbit Developer Account

If you haven't already, go to https://dev.fitbit.com and sign in with your Fitbit account.

## 2. Register a New Application

1. Navigate to https://dev.fitbit.com/apps/new
2. Fill in the form:

| Field | Value |
|---|---|
| **Application Name** | Your company name + Health Tracker (e.g. "Acme Health Tracker") |
| **Description** | Employee health tracking application |
| **Application Website URL** | `https://yourdomain.com` |
| **Organization** | Your company name |
| **Organization Website URL** | `https://yourdomain.com` |
| **Terms of Service URL** | `https://yourdomain.com/tos` |
| **Privacy Policy URL** | `https://yourdomain.com/privacy` |
| **OAuth 2.0 Application Type** | **Server** |
| **Redirect URL** | `http://localhost:8000/fitbit/callback/` (for dev) |
| **Default Access Type** | **Read Only** |

3. Click **Register** and agree to the terms.

## 3. Get Your Credentials

After registration, you'll see your app details page with:
- **OAuth 2.0 Client ID** — copy this
- **Client Secret** — click "Show" and copy this

## 4. Configure Your .env File

Open `.env` in the project root and set:

```
FITBIT_CLIENT_ID=<your-client-id>
FITBIT_CLIENT_SECRET=<your-client-secret>
FITBIT_REDIRECT_URI=http://localhost:8000/fitbit/callback/
```

**Important:** The `FITBIT_REDIRECT_URI` must match the Redirect URL you registered
in the Fitbit developer portal **exactly** (including trailing slash).

## 5. Required Scopes

This application requests the following scopes (configured in `settings.py`):
- `activity` — steps, distance, calories, active minutes
- `heartrate` — resting heart rate
- `sleep` — sleep duration and efficiency

All scopes are **read-only**. The app never writes data to a user's Fitbit account.

## 6. For Production

When deploying to your server:

1. Go back to https://dev.fitbit.com/apps and edit your application
2. Update the **Redirect URL** to: `https://yourdomain.com/fitbit/callback/`
3. Update your server's `.env` to match:
   ```
   FITBIT_REDIRECT_URI=https://yourdomain.com/fitbit/callback/
   ```

## 7. Employee Authorization

Each employee connects their Fitbit account by:

1. Logging into the Django admin at `https://yourdomain.com/admin/`
2. Navigating to `https://yourdomain.com/fitbit/connect/`
3. Granting permissions on the Fitbit authorization page
4. Being redirected back to the dashboard

This is a one-time process. The app automatically refreshes tokens — employees
never need to re-authorize unless they explicitly revoke access.
