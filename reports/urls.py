from django.urls import path, re_path

from . import views

urlpatterns = [
    path('reports', views.reports, name='reports'),
    path('reports/<uuid:report_id>/confirm', views.confirm_report, name='confirm-report'),
    re_path(r'^(?P<rest>.*)$', views.api_not_found),
]
