from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/social/", include("apps.social.urls")),
    path("api/v1/messages/", include("apps.messaging.urls")),
    path("api/v1/communities/", include("apps.communities.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path(
        "api/v1/schema/",
        SpectacularAPIView.as_view(urlconf="config.api_v1_urls"),
        name="openapi-schema",
    ),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="openapi-schema"),
        name="api-docs",
    ),
]
