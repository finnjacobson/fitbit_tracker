from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('fitbit/', include('fitbit_tracker.urls')),
]
