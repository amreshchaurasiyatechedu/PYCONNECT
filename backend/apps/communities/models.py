from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

INVITATION_LIFETIME = timedelta(days=7)


def default_invitation_expiry():
    return timezone.now() + INVITATION_LIFETIME


class Community(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        PRIVATE = "private", "Private"

    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.CharField(max_length=500, blank=True)
    visibility = models.CharField(max_length=10, choices=Visibility.choices, default=Visibility.PUBLIC)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="communities_created")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)
        indexes = [models.Index(fields=("visibility", "created_at"))]


class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MODERATOR = "moderator", "Moderator"
        MEMBER = "member", "Member"

    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_memberships")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("community", "user"), name="unique_community_membership"),
            models.CheckConstraint(
                condition=Q(role__in=("owner", "moderator", "member")),
                name="community_membership_valid_role",
            ),
        ]
        indexes = [
            models.Index(fields=("user", "joined_at")),
            models.Index(fields=("community", "joined_at")),
        ]


class CommunityInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        EXPIRED = "expired", "Expired"
        REVOKED = "revoked", "Revoked"

    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="invitations")
    inviter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_invitations_sent",
    )
    invitee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_invitations_received",
        null=True,
        blank=True,
    )
    token_digest = models.CharField(max_length=64, unique=True, null=True, blank=True)
    pending_key = models.CharField(max_length=80, unique=True, null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=default_invitation_expiry)
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=("pending", "accepted", "declined", "expired", "revoked")),
                name="community_invitation_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(invitee__isnull=True) | ~Q(inviter=F("invitee")),
                name="community_invitation_not_self",
            ),
            models.CheckConstraint(
                condition=Q(status="accepted", accepted_at__isnull=False) | ~Q(status="accepted"),
                name="community_invitation_accepted_timestamp",
            ),
        ]
        indexes = [
            models.Index(fields=("community", "status", "expires_at")),
            models.Index(fields=("invitee", "status", "expires_at")),
        ]

    def save(self, *args, **kwargs):
        if self.status == self.Status.PENDING:
            subject = self.invitee_id if self.invitee_id is not None else "share"
            self.pending_key = f"{self.community_id}:{subject}"
        else:
            self.pending_key = None
        super().save(*args, **kwargs)


class CommunityMessage(models.Model):
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_messages")
    content = models.CharField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
        indexes = [models.Index(fields=("community", "created_at"))]
