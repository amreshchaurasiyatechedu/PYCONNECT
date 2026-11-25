import pytest
import hashlib
import secrets
from datetime import timedelta

from asgiref.sync import async_to_sync, sync_to_async
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.social.models import Block, ConnectionRequest
from apps.accounts.sessions import invalidate_websocket_sessions
from .auth import consume_ticket
from .models import Conversation, WebSocketTicket


@pytest.mark.django_db
def test_message_access_requires_participation_and_no_block():
    alice = User.objects.create_user(email="alice@example.com", username="alice", password="long-password-123")
    bob = User.objects.create_user(email="bob@example.com", username="bob", password="long-password-123")
    outsider = User.objects.create_user(email="outsider@example.com", username="outsider", password="long-password-123")
    ConnectionRequest.objects.create(sender=alice, recipient=bob, status=ConnectionRequest.Status.ACCEPTED)
    conversation = Conversation.objects.create(low_user=alice, high_user=bob)
    client = APIClient()
    client.force_authenticate(outsider)
    url = reverse("messages", kwargs={"conversation_id": conversation.id})
    assert client.get(url).status_code == 403

    client.force_authenticate(alice)
    assert client.post(url, {"content": "Hello"}, format="json").status_code == 201
    Block.objects.create(blocker=bob, blocked=alice)
    assert client.post(url, {"content": "Are you there?"}, format="json").status_code == 403


@pytest.mark.django_db
def test_websocket_tickets_are_short_lived_and_single_use():
    user = User.objects.create_user(email="socket@example.com", username="socket", password="long-password-123")
    raw_ticket = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw_ticket.encode()).hexdigest()
    WebSocketTicket.objects.create(user=user, digest=digest, expires_at=timezone.now() + timedelta(seconds=60))

    assert async_to_sync(consume_ticket)(digest).id == user.id
    assert async_to_sync(consume_ticket)(digest) is None


@pytest.mark.django_db(transaction=True)
def test_authenticated_websocket_can_send_to_conversation():
    alice = User.objects.create_user(email="ws-alice@example.com", username="wsalice", password="long-password-123")
    bob = User.objects.create_user(email="ws-bob@example.com", username="wsbob", password="long-password-123")
    ConnectionRequest.objects.create(sender=alice, recipient=bob, status=ConnectionRequest.Status.ACCEPTED)
    conversation = Conversation.objects.create(low_user=alice, high_user=bob)
    raw_ticket = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw_ticket.encode()).hexdigest()
    WebSocketTicket.objects.create(user=alice, digest=digest, expires_at=timezone.now() + timedelta(seconds=60))

    from channels.testing import WebsocketCommunicator
    from config.asgi import application

    async def exchange_message():
        communicator = WebsocketCommunicator(
            application,
            f"/ws/conversations/{conversation.id}/?ticket={raw_ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await communicator.connect()
        assert connected
        await communicator.send_json_to({"content": "Hello from a socket"})
        response = await communicator.receive_json_from(timeout=2)
        assert response["type"] == "message"
        assert response["message"]["content"] == "Hello from a socket"
        await communicator.disconnect()

    async_to_sync(exchange_message)()
    assert conversation.messages.count() == 1


@pytest.mark.django_db(transaction=True)
def test_session_invalidation_closes_active_websocket_and_deletes_unused_tickets():
    user = User.objects.create_user(email="revoke@example.com", username="revoke", password="long-password-123")
    other_user = User.objects.create_user(email="revoke-other@example.com", username="revokeother", password="long-password-123")
    ConnectionRequest.objects.create(sender=user, recipient=other_user, status=ConnectionRequest.Status.ACCEPTED)
    conversation = Conversation.objects.create(low_user=user, high_user=other_user)
    raw_ticket = secrets.token_urlsafe(32)
    WebSocketTicket.objects.create(
        user=user,
        digest=hashlib.sha256(raw_ticket.encode()).hexdigest(),
        expires_at=timezone.now() + timedelta(seconds=60),
    )

    from channels.testing import WebsocketCommunicator
    from config.asgi import application

    async def close_session_socket():
        communicator = WebsocketCommunicator(
            application,
            f"/ws/conversations/{conversation.id}/?ticket={raw_ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await communicator.connect()
        assert connected
        await sync_to_async(invalidate_websocket_sessions)(user.id)
        close_event = await communicator.receive_output(timeout=2)
        assert close_event == {"type": "websocket.close", "code": 4401}
        await communicator.wait()

    async_to_sync(close_session_socket)()
    assert not WebSocketTicket.objects.filter(user=user).exists()


@pytest.mark.django_db(transaction=True)
def test_websocket_typing_status_reaches_only_the_other_participant():
    alice = User.objects.create_user(email="typing-alice@example.com", username="typingalice", password="long-password-123")
    bob = User.objects.create_user(email="typing-bob@example.com", username="typingbob", password="long-password-123")
    ConnectionRequest.objects.create(sender=alice, recipient=bob, status=ConnectionRequest.Status.ACCEPTED)
    conversation = Conversation.objects.create(low_user=alice, high_user=bob)
    alice_ticket = secrets.token_urlsafe(32)
    bob_ticket = secrets.token_urlsafe(32)
    WebSocketTicket.objects.create(
        user=alice,
        digest=hashlib.sha256(alice_ticket.encode()).hexdigest(),
        expires_at=timezone.now() + timedelta(seconds=60),
    )
    WebSocketTicket.objects.create(
        user=bob,
        digest=hashlib.sha256(bob_ticket.encode()).hexdigest(),
        expires_at=timezone.now() + timedelta(seconds=60),
    )

    from channels.testing import WebsocketCommunicator
    from config.asgi import application

    async def exchange_typing_status():
        alice_socket = WebsocketCommunicator(
            application,
            f"/ws/conversations/{conversation.id}/?ticket={alice_ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        bob_socket = WebsocketCommunicator(
            application,
            f"/ws/conversations/{conversation.id}/?ticket={bob_ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        alice_connected, _ = await alice_socket.connect()
        bob_connected, _ = await bob_socket.connect()
        assert alice_connected and bob_connected

        await alice_socket.send_json_to({"type": "typing", "is_typing": True})
        update = await bob_socket.receive_json_from(timeout=2)
        assert update == {"type": "typing", "username": "typingalice", "is_typing": True}
        assert await alice_socket.receive_nothing(timeout=0.1)

        await alice_socket.send_json_to({"type": "typing", "is_typing": "true"})
        invalid_update = await alice_socket.receive_json_from(timeout=2)
        assert invalid_update["type"] == "error"
        await alice_socket.disconnect()
        await bob_socket.disconnect()

    async_to_sync(exchange_typing_status)()
