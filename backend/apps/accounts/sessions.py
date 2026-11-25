from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from apps.messaging.models import WebSocketTicket


def invalidate_websocket_sessions(user_id):
    WebSocketTicket.objects.filter(user_id=user_id).delete()
    async_to_sync(get_channel_layer().group_send)(
        f"user_session_{user_id}",
        {"type": "session.invalidated"},
    )
