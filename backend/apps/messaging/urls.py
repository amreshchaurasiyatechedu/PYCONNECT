from django.urls import path

from .views import ConversationListCreateView, MessageListCreateView, WebSocketTicketView

urlpatterns = [
    path("conversations/", ConversationListCreateView.as_view(), name="conversations"),
    path("conversations/<int:conversation_id>/messages/", MessageListCreateView.as_view(), name="messages"),
    path("websocket-ticket/", WebSocketTicketView.as_view(), name="websocket-ticket"),
]
