import hashlib
import secrets
from datetime import timedelta

import pytest
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.messaging.models import WebSocketTicket
from apps.notifications.models import Notification
from apps.social.models import Block
from .models import Community, CommunityInvitation, CommunityMessage, Membership


def create_community(owner, slug="group-room", visibility=Community.Visibility.PUBLIC):
    community = Community.objects.create(
        name="Group",
        slug=slug,
        visibility=visibility,
        created_by=owner,
    )
    Membership.objects.create(community=community, user=owner, role=Membership.Role.OWNER)
    return community


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.mark.django_db(transaction=True)
def test_community_member_can_send_a_realtime_message():
    user = User.objects.create_user(email="group@example.com", username="groupmember", password="long-password-123")
    community = Community.objects.create(name="Group", slug="group-room", created_by=user)
    Membership.objects.create(community=community, user=user, role=Membership.Role.OWNER)
    raw_ticket = secrets.token_urlsafe(32)
    WebSocketTicket.objects.create(
        user=user,
        digest=hashlib.sha256(raw_ticket.encode()).hexdigest(),
        expires_at=timezone.now() + timedelta(seconds=60),
    )

    from config.asgi import application

    async def exchange_message():
        communicator = WebsocketCommunicator(
            application,
            f"/ws/communities/{community.id}/?ticket={raw_ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await communicator.connect()
        assert connected
        await communicator.send_json_to({"content": "Hello, group"})
        response = await communicator.receive_json_from(timeout=2)
        assert response["type"] == "message"
        assert response["message"]["content"] == "Hello, group"
        await communicator.disconnect()

    async_to_sync(exchange_message)()
    assert community.messages.count() == 1


@pytest.mark.django_db
def test_only_community_owner_can_delete_a_community():
    owner = User.objects.create_user(email="owner-group@example.com", username="groupowner", password="long-password-123")
    member = User.objects.create_user(email="member-group@example.com", username="groupother", password="long-password-123")
    community = Community.objects.create(name="Group", slug="delete-group", created_by=owner)
    Membership.objects.create(community=community, user=owner, role=Membership.Role.OWNER)
    Membership.objects.create(community=community, user=member)
    CommunityMessage.objects.create(community=community, sender=member, content="Keep this private")

    client = APIClient()
    client.force_authenticate(member)
    delete_url = reverse("community-delete", kwargs={"pk": community.id})
    assert client.delete(delete_url).status_code == 404
    client.force_authenticate(owner)
    assert client.delete(delete_url).status_code == 204
    assert not Community.objects.filter(pk=community.id).exists()
    assert not CommunityMessage.objects.filter(community_id=community.id).exists()


@pytest.mark.django_db
def test_direct_invitation_is_notified_accepted_once_and_duplicate_is_rejected():
    cache.clear()
    owner = User.objects.create_user(email="invite-owner@example.com", username="inviteowner", password="long-password-123")
    invitee = User.objects.create_user(email="invitee@example.com", username="invitee", password="long-password-123")
    community = create_community(owner, "invite-room")
    owner_client = client_for(owner)
    invite_url = reverse("community-invitations", kwargs={"pk": community.id})

    sent = owner_client.post(invite_url, {"invitee_id": invitee.id}, format="json")

    assert sent.status_code == 201
    invitation = CommunityInvitation.objects.get(pk=sent.data["id"])
    assert invitation.status == CommunityInvitation.Status.PENDING
    assert invitation.expires_at > timezone.now()
    assert "token" not in sent.data
    assert Notification.objects.filter(recipient=invitee, kind=Notification.Kind.COMMUNITY).count() == 1
    assert owner_client.post(invite_url, {"invitee_id": invitee.id}, format="json").status_code == 409
    assert Notification.objects.filter(recipient=invitee, kind=Notification.Kind.COMMUNITY).count() == 1

    invitee_client = client_for(invitee)
    inbox = invitee_client.get(reverse("community-invitation-inbox"))
    assert inbox.status_code == 200
    assert [item["id"] for item in inbox.data["results"]] == [invitation.id]
    accepted = invitee_client.post(
        reverse("community-invitation-accept", kwargs={"pk": invitation.id}),
        {},
        format="json",
    )

    assert accepted.status_code == 200
    assert Membership.objects.filter(community=community, user=invitee).exists()
    invitation.refresh_from_db()
    assert invitation.status == CommunityInvitation.Status.ACCEPTED
    assert invitation.accepted_at is not None
    assert invitee_client.post(
        reverse("community-invitation-accept", kwargs={"pk": invitation.id}),
        {},
        format="json",
    ).status_code == 409
    assert Notification.objects.filter(recipient=owner, kind=Notification.Kind.COMMUNITY).count() == 1


@pytest.mark.django_db
def test_direct_invitation_can_be_declined_cancelled_and_expires():
    cache.clear()
    owner = User.objects.create_user(email="invite-owner2@example.com", username="inviteowner2", password="long-password-123")
    invitee = User.objects.create_user(email="invitee2@example.com", username="invitee2", password="long-password-123")
    community = create_community(owner, "invite-room-two")
    owner_client = client_for(owner)
    invitee_client = client_for(invitee)
    invite_url = reverse("community-invitations", kwargs={"pk": community.id})

    declined_response = owner_client.post(invite_url, {"invitee_id": invitee.id}, format="json")
    invitation_id = declined_response.data["id"]
    declined = invitee_client.post(
        reverse("community-invitation-decline", kwargs={"pk": invitation_id}),
        {},
        format="json",
    )
    assert declined.status_code == 200
    assert CommunityInvitation.objects.get(pk=invitation_id).status == CommunityInvitation.Status.DECLINED
    assert invitee_client.post(
        reverse("community-invitation-decline", kwargs={"pk": invitation_id}),
        {},
        format="json",
    ).status_code == 409
    assert Notification.objects.filter(recipient=owner, kind=Notification.Kind.COMMUNITY).count() == 1

    cancelled_response = owner_client.post(invite_url, {"invitee_id": invitee.id}, format="json")
    cancelled_id = cancelled_response.data["id"]
    assert owner_client.delete(
        reverse("community-invitation-cancel", kwargs={"pk": cancelled_id})
    ).status_code == 204
    assert CommunityInvitation.objects.get(pk=cancelled_id).status == CommunityInvitation.Status.REVOKED
    assert invitee_client.post(
        reverse("community-invitation-accept", kwargs={"pk": cancelled_id}),
        {},
        format="json",
    ).status_code == 409

    expired = CommunityInvitation.objects.create(
        community=community,
        inviter=owner,
        invitee=invitee,
        expires_at=timezone.now() - timedelta(seconds=1),
    )
    expired_response = invitee_client.post(
        reverse("community-invitation-accept", kwargs={"pk": expired.id}),
        {},
        format="json",
    )
    assert expired_response.status_code == 410
    expired.refresh_from_db()
    assert expired.status == CommunityInvitation.Status.EXPIRED


@pytest.mark.django_db
def test_private_share_link_is_hashed_single_use_revocable_and_expires():
    cache.clear()
    owner = User.objects.create_user(email="share-owner@example.com", username="shareowner", password="long-password-123")
    first = User.objects.create_user(email="share-first@example.com", username="sharefirst", password="long-password-123")
    second = User.objects.create_user(email="share-second@example.com", username="sharesecond", password="long-password-123")
    community = create_community(owner, "private-share", Community.Visibility.PRIVATE)
    owner_client = client_for(owner)
    first_client = client_for(first)
    second_client = client_for(second)
    share_url = reverse("community-share-link", kwargs={"pk": community.id})

    link = owner_client.post(share_url, {}, format="json")

    assert link.status_code == 200
    assert link.data["revocable"] is True
    invitation = CommunityInvitation.objects.get(community=community, invitee__isnull=True)
    raw_token = link.data["url"].split("#invite=", 1)[1]
    assert invitation.token_digest == hashlib.sha256(raw_token.encode()).hexdigest()
    assert invitation.token_digest != raw_token
    assert invitation.expires_at - timezone.now() <= timedelta(days=7)
    assert owner_client.post(reverse("community-join", kwargs={"pk": community.id}), {}, format="json").status_code == 403

    accepted = first_client.post(
        reverse("community-share-accept"),
        {"token": raw_token},
        format="json",
    )
    assert accepted.status_code == 200
    assert Membership.objects.filter(community=community, user=first).exists()
    invitation.refresh_from_db()
    assert invitation.status == CommunityInvitation.Status.ACCEPTED
    assert invitation.invitee == first
    assert second_client.post(
        reverse("community-share-accept"),
        {"token": raw_token},
        format="json",
    ).status_code == 404

    replacement_link = owner_client.post(share_url, {}, format="json")
    replacement_token = replacement_link.data["url"].split("#invite=", 1)[1]
    assert owner_client.delete(share_url).status_code == 204
    assert CommunityInvitation.objects.get(token_digest=hashlib.sha256(replacement_token.encode()).hexdigest()).status == CommunityInvitation.Status.REVOKED
    assert second_client.post(
        reverse("community-share-accept"),
        {"token": replacement_token},
        format="json",
    ).status_code == 410

    expired_token = secrets.token_urlsafe(32)
    expired = CommunityInvitation.objects.create(
        community=community,
        inviter=owner,
        token_digest=hashlib.sha256(expired_token.encode()).hexdigest(),
        expires_at=timezone.now() - timedelta(seconds=1),
    )
    assert second_client.post(
        reverse("community-share-accept"),
        {"token": expired_token},
        format="json",
    ).status_code == 410
    expired.refresh_from_db()
    assert expired.status == CommunityInvitation.Status.EXPIRED


@pytest.mark.django_db
def test_public_join_is_idempotent_owner_cannot_leave_and_member_can_leave():
    cache.clear()
    owner = User.objects.create_user(email="join-owner@example.com", username="joinowner", password="long-password-123")
    member = User.objects.create_user(email="join-member@example.com", username="joinmember", password="long-password-123")
    community = create_community(owner, "join-room")
    member_client = client_for(member)

    join_url = reverse("community-join", kwargs={"pk": community.id})
    assert member_client.post(join_url, {}, format="json").status_code == 200
    assert member_client.post(join_url, {}, format="json").status_code == 200
    assert Membership.objects.filter(community=community, user=member).count() == 1
    assert member_client.delete(join_url).status_code == 204
    assert not Membership.objects.filter(community=community, user=member).exists()
    assert client_for(owner).delete(join_url).status_code == 403
    assert Membership.objects.filter(community=community, user=owner, role=Membership.Role.OWNER).exists()


@pytest.mark.django_db
def test_member_list_search_roles_removal_and_owner_protection():
    cache.clear()
    owner = User.objects.create_user(email="members-owner@example.com", username="membersowner", password="long-password-123")
    moderator = User.objects.create_user(email="members-mod@example.com", username="membersmod", password="long-password-123")
    member = User.objects.create_user(email="members-member@example.com", username="membersmember", password="long-password-123")
    community = create_community(owner, "members-room")
    Membership.objects.create(community=community, user=moderator, role=Membership.Role.MODERATOR)
    Membership.objects.create(community=community, user=member)

    members_url = reverse("community-members", kwargs={"pk": community.id})
    listing = client_for(member).get(members_url, {"q": "membersmod"})
    assert listing.status_code == 200
    assert listing.data["count"] == 1
    assert listing.data["results"][0]["role"] == Membership.Role.MODERATOR
    assert client_for(User.objects.create_user(email="outsider@example.com", username="outsider", password="long-password-123")).get(members_url).status_code == 403

    management_url = reverse(
        "community-member-management",
        kwargs={"pk": community.id, "user_id": member.id},
    )
    assert client_for(moderator).patch(management_url, {"role": "moderator"}, format="json").status_code == 403
    assert client_for(owner).patch(management_url, {"role": "moderator"}, format="json").status_code == 200
    assert Membership.objects.get(community=community, user=member).role == Membership.Role.MODERATOR
    assert Notification.objects.filter(recipient=member, kind=Notification.Kind.COMMUNITY).count() == 1

    owner_management_url = reverse(
        "community-member-management",
        kwargs={"pk": community.id, "user_id": owner.id},
    )
    assert client_for(owner).delete(owner_management_url).status_code == 403
    assert client_for(moderator).delete(
        reverse("community-member-management", kwargs={"pk": community.id, "user_id": member.id})
    ).status_code == 403

    assert client_for(owner).delete(management_url).status_code == 204
    assert not Membership.objects.filter(community=community, user=member).exists()
    assert Notification.objects.filter(recipient=member, kind=Notification.Kind.COMMUNITY).count() == 2


@pytest.mark.django_db
def test_owner_can_transfer_ownership_and_public_share_link_does_not_expire():
    cache.clear()
    owner = User.objects.create_user(email="transfer-owner@example.com", username="transferowner", password="long-password-123")
    member = User.objects.create_user(email="transfer-member@example.com", username="transfermember", password="long-password-123")
    community = create_community(owner, "transfer-room")
    Membership.objects.create(community=community, user=member)

    transfer = client_for(owner).post(
        reverse("community-transfer-ownership", kwargs={"pk": community.id}),
        {"user_id": member.id},
        format="json",
    )
    assert transfer.status_code == 200
    assert Membership.objects.get(community=community, user=owner).role == Membership.Role.MEMBER
    assert Membership.objects.get(community=community, user=member).role == Membership.Role.OWNER
    assert Notification.objects.filter(recipient=member, kind=Notification.Kind.COMMUNITY).count() == 1

    link = client_for(member).post(
        reverse("community-share-link", kwargs={"pk": community.id}),
        {},
        format="json",
    )
    assert link.status_code == 200
    assert link.data["revocable"] is False
    assert link.data["expires_at"] is None
    assert "community=transfer-room" in link.data["url"]


@pytest.mark.django_db
def test_blocked_people_cannot_be_invited_or_join_a_community():
    cache.clear()
    owner = User.objects.create_user(email="blocked-owner@example.com", username="blockedowner", password="long-password-123")
    member = User.objects.create_user(email="blocked-member@example.com", username="blockedmember", password="long-password-123")
    blocked = User.objects.create_user(email="blocked-user@example.com", username="blockeduser", password="long-password-123")
    community = create_community(owner, "blocked-room")
    Membership.objects.create(community=community, user=member)
    Block.objects.create(blocker=member, blocked=blocked)

    invite_response = client_for(owner).post(
        reverse("community-invitations", kwargs={"pk": community.id}),
        {"invitee_id": blocked.id},
        format="json",
    )
    assert invite_response.status_code == 400
    assert not CommunityInvitation.objects.filter(community=community, invitee=blocked).exists()

    public = Community.objects.create(name="Public", slug="blocked-public", created_by=owner)
    Membership.objects.create(community=public, user=owner, role=Membership.Role.OWNER)
    Membership.objects.create(community=public, user=member)
    join_response = client_for(blocked).post(reverse("community-join", kwargs={"pk": public.id}), {}, format="json")
    assert join_response.status_code == 400
    assert not Membership.objects.filter(community=public, user=blocked).exists()


@pytest.mark.django_db
def test_owner_only_settings_and_invitation_search_states():
    cache.clear()
    owner = User.objects.create_user(email="search-owner@example.com", username="searchowner", password="long-password-123")
    invited = User.objects.create_user(email="search-invited@example.com", username="searchinvited", password="long-password-123")
    community = create_community(owner, "search-room")
    owner_client = client_for(owner)
    invite_response = owner_client.post(
        reverse("community-invitations", kwargs={"pk": community.id}),
        {"invitee_id": invited.id},
        format="json",
    )
    candidates = owner_client.get(
        reverse("community-invite-candidates", kwargs={"pk": community.id}),
        {"q": "searchinvited"},
    )
    assert candidates.status_code == 200
    assert candidates.data[0]["status"] == "pending"
    assert candidates.data[0]["invitation_id"] == invite_response.data["id"]

    settings_url = reverse("community-settings", kwargs={"pk": community.id})
    assert owner_client.patch(settings_url, {"visibility": "private"}, format="json").status_code == 200
    assert community.__class__.objects.get(pk=community.pk).visibility == Community.Visibility.PRIVATE
    assert client_for(invited).patch(settings_url, {"visibility": "public"}, format="json").status_code == 403

    private_link = owner_client.post(
        reverse("community-share-link", kwargs={"pk": community.id}),
        {},
        format="json",
    )
    token = private_link.data["url"].split("#invite=", 1)[1]
    assert owner_client.patch(settings_url, {"visibility": "public"}, format="json").status_code == 200
    assert CommunityInvitation.objects.get(
        community=community,
        token_digest=hashlib.sha256(token.encode()).hexdigest(),
    ).status == CommunityInvitation.Status.REVOKED


@pytest.mark.django_db
def test_moderators_can_invite_and_remove_regular_members():
    cache.clear()
    owner = User.objects.create_user(email="moderator-owner@example.com", username="moderatorowner", password="long-password-123")
    moderator = User.objects.create_user(email="moderator-admin@example.com", username="moderatoradmin", password="long-password-123")
    invitee = User.objects.create_user(email="moderator-invitee@example.com", username="moderatorinvitee", password="long-password-123")
    member = User.objects.create_user(email="moderator-member@example.com", username="moderatorregmember", password="long-password-123")
    community = create_community(owner, "moderator-permissions")
    Membership.objects.create(community=community, user=moderator, role=Membership.Role.MODERATOR)
    Membership.objects.create(community=community, user=member)
    moderator_client = client_for(moderator)

    invite_response = moderator_client.post(
        reverse("community-invitations", kwargs={"pk": community.id}),
        {"invitee_id": invitee.id},
        format="json",
    )
    assert invite_response.status_code == 201
    removal_response = moderator_client.delete(
        reverse(
            "community-member-management",
            kwargs={"pk": community.id, "user_id": member.id},
        )
    )
    assert removal_response.status_code == 204
    assert not Membership.objects.filter(community=community, user=member).exists()


@pytest.mark.django_db
def test_database_constraints_reject_duplicate_memberships_and_invalid_roles():
    owner = User.objects.create_user(email="constraint-owner@example.com", username="constraintowner", password="long-password-123")
    community = create_community(owner, "constraint-room")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Membership.objects.create(community=community, user=owner, role=Membership.Role.OWNER)

    user = User.objects.create_user(email="constraint-user@example.com", username="constraintuser", password="long-password-123")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Membership.objects.create(community=community, user=user, role="administrator")
