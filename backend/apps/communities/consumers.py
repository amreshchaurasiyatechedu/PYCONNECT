from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import CommunityMessage, Membership
from .serializers import CommunityMessageSerializer


class CommunityConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        community_id = self.scope["url_route"]["kwargs"]["community_id"]
        if not user or not user.is_authenticated or not await self.is_member(community_id, user.id):
            await self.close(code=4403)
            return
        self.community_id = community_id
        self.group_name = f"community_{community_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        self.session_group = f"user_session_{user.id}"
        await self.channel_layer.group_add(self.session_group, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        if hasattr(self, "session_group"):
            await self.channel_layer.group_discard(self.session_group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        text = content.get("content", "")
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            await self.send_json({"type": "error", "message": "Message must contain 1-4000 characters."})
            return
        message = await self.create_message(self.community_id, self.scope["user"].id, text.strip())
        if message is None:
            await self.close(code=4403)
            return
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "community.message", "message": message},
        )

    async def community_message(self, event):
        await self.send_json({"type": "message", "message": event["message"]})

    async def membership_removed(self, event):
        if self.scope["user"].id == event["user_id"]:
            await self.close(code=4403)

    async def session_invalidated(self, event):
        await self.close(code=4401)

    @database_sync_to_async
    def is_member(self, community_id, user_id):
        return Membership.objects.filter(community_id=community_id, user_id=user_id).exists()

    @database_sync_to_async
    def create_message(self, community_id, user_id, content):
        if not Membership.objects.filter(community_id=community_id, user_id=user_id).exists():
            return None
        message = CommunityMessage.objects.create(community_id=community_id, sender_id=user_id, content=content)
        return CommunityMessageSerializer(message).data
