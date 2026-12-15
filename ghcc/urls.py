from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("church.urls")),
    path("dashboard/", include("church.dashboard")),
    path("owner/", include("church.owner")),
]