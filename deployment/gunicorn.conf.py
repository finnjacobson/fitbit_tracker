bind = '127.0.0.1:8000'
workers = 2
worker_class = 'gthread'
threads = 4
timeout = 120
accesslog = '/var/log/gunicorn/access.log'
errorlog = '/var/log/gunicorn/error.log'
loglevel = 'info'
