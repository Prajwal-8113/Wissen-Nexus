from django.urls import include, path

urlpatterns = [
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.integrations.urls")),
    path("", include("apps.dashboard.urls")),
]
