"""Top-level URLs. The app's own pages and files are served by WhiteNoise before
these patterns are checked, so only the API and the admin site are listed here."""
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = 'Mausam admin'
admin.site.site_title = 'Mausam admin'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('reports.urls')),
]
