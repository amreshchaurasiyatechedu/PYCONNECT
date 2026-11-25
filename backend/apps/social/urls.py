from django.urls import path

from .views import BlockDeleteView, BlockListCreateView, ConnectionRequestListCreateView, ConnectionRequestRespondView, ReportCreateView, UserDirectoryView

urlpatterns = [
    path("users/", UserDirectoryView.as_view(), name="user-directory"),
    path("connections/", ConnectionRequestListCreateView.as_view(), name="connections"),
    path("connections/<int:pk>/respond/", ConnectionRequestRespondView.as_view(), name="connection-respond"),
    path("blocks/", BlockListCreateView.as_view(), name="blocks"),
    path("blocks/<int:user_id>/", BlockDeleteView.as_view(), name="block-delete"),
    path("reports/", ReportCreateView.as_view(), name="reports"),
]
