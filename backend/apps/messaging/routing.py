from django.urls import path

from apps.communities.consumers import CommunityConsumer
from .auth import TicketAuthMiddleware
from .consumers import ConversationConsumer

websocket_urlpatterns = [
    path("ws/conversations/<int:conversation_id>/", TicketAuthMiddleware(ConversationConsumer.as_asgi())),
    path("ws/communities/<int:community_id>/", TicketAuthMiddleware(CommunityConsumer.as_asgi())),
]
