# AWS EC2 Deployment Guide

## 1. Launch an EC2 Instance

1. Go to the AWS Console > EC2 > Launch Instance
2. Settings:
   - **AMI:** Ubuntu 22.04 LTS
   - **Instance type:** t3.small (2 vCPU, 2 GB RAM)
   - **Storage:** 20 GB gp3
   - **Key pair:** Create or select an SSH key pair
3. **Security Group** — allow inbound:
   - Port 22 (SSH) — your IP only
   - Port 80 (HTTP) — 0.0.0.0/0
   - Port 443 (HTTPS) — 0.0.0.0/0
4. Launch the instance and note the public IP address.

## 2. Point Your Domain

Create an A record for your domain pointing to the EC2 public IP.
Wait for DNS propagation before proceeding with SSL (Step 8).

## 3. SSH Into the Instance

```bash
ssh -i your-key.pem ubuntu@<your-ec2-ip>
```

## 4. Install System Dependencies

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip \
    mysql-server redis-server nginx certbot python3-certbot-nginx \
    pkg-config libmysqlclient-dev build-essential git
```

## 5. Configure MySQL

```bash
sudo mysql
```

```sql
CREATE DATABASE fitbit_tracking CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'fitbit_app'@'localhost' IDENTIFIED BY '<strong-password>';
GRANT ALL PRIVILEGES ON fitbit_tracking.* TO 'fitbit_app'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

## 6. Deploy the Application

```bash
cd /home/ubuntu
git clone <your-repo-url> fitbit_tracking
cd fitbit_tracking

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 7. Configure Environment

```bash
cp .env.example .env
nano .env
```

Set production values:
```
SECRET_KEY=<generate-a-new-random-key>
DEBUG=False
ALLOWED_HOSTS=yourdomain.com

DB_NAME=fitbit_tracking
DB_USER=fitbit_app
DB_PASSWORD=<the-password-from-step-5>
DB_HOST=127.0.0.1
DB_PORT=3306

FITBIT_CLIENT_ID=<your-fitbit-client-id>
FITBIT_CLIENT_SECRET=<your-fitbit-client-secret>
FITBIT_REDIRECT_URI=https://yourdomain.com/fitbit/callback/

CELERY_BROKER_URL=redis://127.0.0.1:6379/0

FITBIT_TOKEN_ENCRYPTION_KEY=<generate-a-fernet-key>
```

Generate a Fernet key:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## 8. Run Migrations and Collect Static

```bash
source venv/bin/activate
python manage.py migrate
python manage.py collectstatic --no-input
python manage.py createsuperuser
```

## 9. Configure Nginx

```bash
sudo cp deployment/nginx_fitbit_tracking.conf /etc/nginx/sites-available/fitbit_tracking
sudo ln -s /etc/nginx/sites-available/fitbit_tracking /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
```

Edit the config to replace `yourdomain.com` with your actual domain:
```bash
sudo nano /etc/nginx/sites-available/fitbit_tracking
```

Test and reload (will initially fail on SSL — that's OK, proceed to certbot):
```bash
sudo nginx -t
```

## 10. Obtain SSL Certificate

```bash
sudo certbot --nginx -d yourdomain.com
```

Follow the prompts. Certbot will automatically configure Nginx for SSL
and set up auto-renewal.

## 11. Set Up Gunicorn Log Directory

```bash
sudo mkdir -p /var/log/gunicorn
sudo chown ubuntu:ubuntu /var/log/gunicorn
```

## 12. Install systemd Services

```bash
sudo cp deployment/gunicorn.service /etc/systemd/system/
sudo cp deployment/celery_worker.service /etc/systemd/system/
sudo cp deployment/celery_beat.service /etc/systemd/system/

sudo systemctl daemon-reload
sudo systemctl enable gunicorn celery_worker celery_beat
sudo systemctl start gunicorn celery_worker celery_beat
```

Verify they're running:
```bash
sudo systemctl status gunicorn
sudo systemctl status celery_worker
sudo systemctl status celery_beat
```

## 13. Update Fitbit Developer App

Go to https://dev.fitbit.com/apps and update your app's Redirect URL to:
```
https://yourdomain.com/fitbit/callback/
```

## 14. Smoke Test

1. Open `https://yourdomain.com/admin/` — log in with your superuser
2. Navigate to `https://yourdomain.com/fitbit/connect/`
3. Authorize with Fitbit
4. Check that the Employee record in admin shows a `fitbit_user_id` and token
5. Wait for the next Celery Beat cycle (4 hours) or trigger a manual sync:
   ```bash
   cd /home/ubuntu/fitbit_tracking
   source venv/bin/activate
   python manage.py shell -c "from fitbit_tracker.tasks import sync_employee; sync_employee.delay(1)"
   ```
6. Check DailyMetrics in admin for the synced data

## Useful Commands

```bash
# View Gunicorn logs
sudo journalctl -u gunicorn -f

# View Celery worker logs
sudo journalctl -u celery_worker -f

# View Celery Beat logs
sudo journalctl -u celery_beat -f

# Restart services after code changes
sudo systemctl restart gunicorn celery_worker celery_beat

# View application log
tail -f /home/ubuntu/fitbit_tracking/fitbit_tracking.log

# Check Redis is running
redis-cli ping

# Check MySQL is running
sudo systemctl status mysql
```

## Adding New Employees

1. Create a Django user in admin: `/admin/auth/user/add/`
2. Give them a username, password, first/last name
3. Have them log in at `https://yourdomain.com/admin/`
4. Direct them to `https://yourdomain.com/fitbit/connect/`
5. They authorize once — the system handles everything from there
