from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic.base import RedirectView

legacy_api_urlpatterns = [
    path("auth/", include("apps.accounts.urls")),
    path("social/", include("apps.social.urls")),
    path("messages/", include("apps.messaging.urls")),
    path("communities/", include("apps.communities.urls")),
    path("notifications/", include("apps.notifications.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(legacy_api_urlpatterns)),
    path("", RedirectView.as_view(url=settings.FRONTEND_ORIGIN, permanent=False), name="home"),
    path("", include("config.api_v1_urls")),
]
