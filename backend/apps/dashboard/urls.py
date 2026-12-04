from django.urls import path
from django.urls.converters import register_converter

from apps.core.converters import CaseInsensitiveUUIDConverter
from . import views

register_converter(CaseInsensitiveUUIDConverter, "case_uuid")

urlpatterns = [
    path("admin/overview", views.AdminOverviewView.as_view(), name="admin-overview"),
    path("admin/analysis", views.AdminAnalysisView.as_view(), name="admin-analysis"),
    path("dashboard/overview", views.DashboardOverviewView.as_view(), name="dashboard-overview"),
    path("datasources/<case_uuid:datasource_id>/analysis", views.DatasourceAnalysisView.as_view(), name="datasource-analysis"),
]
