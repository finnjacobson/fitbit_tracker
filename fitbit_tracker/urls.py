from django.urls import path

from . import views

app_name = 'fitbit_tracker'

urlpatterns = [
    path('connect/', views.fitbit_connect, name='fitbit_connect'),
    path('callback/', views.fitbit_callback, name='fitbit_callback'),
    path('dashboard/', views.dashboard, name='dashboard'),
]
