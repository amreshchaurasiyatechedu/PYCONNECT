from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db.models import Q

from apps.social.models import Block, ConnectionRequest
from apps.notifications.models import Notification
from apps.accounts.models import User
from .models import Conversation, Message
from .serializers import MessageSerializer


class ConversationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        conversation = await self.get_conversation()
        if not user or not user.is_authenticated or not conversation or not await self.can_access(conversation, user.id):
            await self.close(code=4403)
            return
        self.conversation_id = conversation.id
        self.group_name = f"conversation_{conversation.id}"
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
        if content.get("type") == "typing":
            is_typing = content.get("is_typing")
            if not isinstance(is_typing, bool):
                await self.send_json({"type": "error", "message": "Typing status must be a boolean."})
                return
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat.typing",
                    "user_id": self.scope["user"].id,
                    "username": self.scope["user"].username,
                    "is_typing": is_typing,
                },
            )
            return

        text = content.get("content", "")
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            await self.send_json({"type": "error", "message": "Message must contain 1-4000 characters."})
            return
        message = await self.create_message(self.conversation_id, self.scope["user"].id, text.strip())
        if message is None:
            await self.close(code=4403)
            return
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "chat.message", "message": message},
        )

    async def chat_message(self, event):
        await self.send_json({"type": "message", "message": event["message"]})

    async def chat_typing(self, event):
        if event["user_id"] != self.scope["user"].id:
            await self.send_json({
                "type": "typing",
                "username": event["username"],
                "is_typing": event["is_typing"],
            })

    async def conversation_blocked(self, event):
        await self.close(code=4403)

    async def session_invalidated(self, event):
        await self.close(code=4401)

    @database_sync_to_async
    def get_conversation(self):
        return Conversation.objects.filter(pk=self.scope["url_route"]["kwargs"]["conversation_id"]).first()

    @database_sync_to_async
    def can_access(self, conversation, user_id):
        is_participant = conversation.low_user_id == user_id or conversation.high_user_id == user_id
        blocked = Block.objects.filter(
            Q(blocker_id=conversation.low_user_id, blocked_id=conversation.high_user_id)
            | Q(blocker_id=conversation.high_user_id, blocked_id=conversation.low_user_id)
        ).exists()
        connected = ConnectionRequest.objects.filter(
            Q(sender_id=conversation.low_user_id, recipient_id=conversation.high_user_id)
            | Q(sender_id=conversation.high_user_id, recipient_id=conversation.low_user_id),
            status=ConnectionRequest.Status.ACCEPTED,
        ).exists()
        return is_participant and not blocked and connected

    @database_sync_to_async
    def create_message(self, conversation_id, sender_id, content):
        conversation = Conversation.objects.filter(pk=conversation_id).first()
        if (
            not conversation
            or not User.objects.filter(pk=sender_id, is_active=True).exists()
            or not self._can_access_sync(conversation, sender_id)
        ):
            return None
        message = Message.objects.create(conversation=conversation, sender_id=sender_id, content=content)
        recipient_id = conversation.high_user_id if conversation.low_user_id == sender_id else conversation.low_user_id
        Notification.objects.create(
            recipient_id=recipient_id,
            actor_id=sender_id,
            kind=Notification.Kind.MESSAGE,
            message=f"New message from {message.sender.username}.",
        )
        return MessageSerializer(message).data

    @staticmethod
    def _can_access_sync(conversation, user_id):
        if user_id not in (conversation.low_user_id, conversation.high_user_id):
            return False
        blocked = Block.objects.filter(
            Q(blocker_id=conversation.low_user_id, blocked_id=conversation.high_user_id)
            | Q(blocker_id=conversation.high_user_id, blocked_id=conversation.low_user_id)
        ).exists()
        connected = ConnectionRequest.objects.filter(
            Q(sender_id=conversation.low_user_id, recipient_id=conversation.high_user_id)
            | Q(sender_id=conversation.high_user_id, recipient_id=conversation.low_user_id),
            status=ConnectionRequest.Status.ACCEPTED,
        ).exists()
        return not blocked and connected
