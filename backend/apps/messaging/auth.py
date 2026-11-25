import hashlib
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.db import transaction
from django.utils import timezone

from .models import WebSocketTicket


@database_sync_to_async
def consume_ticket(digest):
    with transaction.atomic():
        ticket = WebSocketTicket.objects.select_for_update().filter(
            digest=digest, expires_at__gt=timezone.now()
        ).select_related("user").first()
        if ticket is None:
            return None
        user = ticket.user
        ticket.delete()
        return user if user.is_active else None


class TicketAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        params = parse_qs(scope.get("query_string", b"").decode("ascii", errors="ignore"))
        ticket = params.get("ticket", [""])[0]
        scope["user"] = await consume_ticket(hashlib.sha256(ticket.encode()).hexdigest()) if ticket else None
        await self.app(scope, receive, send)
