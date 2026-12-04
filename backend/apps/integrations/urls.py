from django.urls import path
from django.urls.converters import register_converter

from apps.core.converters import CaseInsensitiveUUIDConverter
from . import views

register_converter(CaseInsensitiveUUIDConverter, "case_uuid")

urlpatterns = [
    path("datasources", views.DatasourceCollectionView.as_view(), name="datasources"),
    path("datasources/<case_uuid:datasource_id>", views.DatasourceDetailView.as_view(), name="datasource-detail"),
]
