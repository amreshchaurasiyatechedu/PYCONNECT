import hashlib
import secrets
from urllib.parse import quote, urlencode

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.notifications.models import Notification
from apps.social.models import Block, ConnectionRequest
from .models import Community, CommunityInvitation, CommunityMessage, INVITATION_LIFETIME, Membership
from .serializers import (
    CommunityInviteCandidateSerializer,
    CommunityInvitationAcceptSerializer,
    CommunityInvitationCreateSerializer,
    CommunityInvitationSerializer,
    CommunityMemberRoleSerializer,
    CommunityMemberSerializer,
    CommunityMessageSerializer,
    CommunitySerializer,
    CommunitySettingsSerializer,
    MembershipSerializer,
    TransferCommunityOwnershipSerializer,
)

User = get_user_model()


def _require_manager(community, user):
    membership = Membership.objects.filter(community=community, user=user).first()
    if membership is None or membership.role not in {Membership.Role.OWNER, Membership.Role.MODERATOR}:
        raise PermissionDenied("Only community owners and moderators can manage members.")
    return membership


def _require_owner(community, user):
    membership = Membership.objects.filter(
        community=community,
        user=user,
        role=Membership.Role.OWNER,
    ).first()
    if membership is None:
        raise PermissionDenied("Only the community owner can change these settings.")
    return membership


def _expire_invitations(queryset):
    queryset.filter(status=CommunityInvitation.Status.PENDING, expires_at__lte=timezone.now()).update(
        status=CommunityInvitation.Status.EXPIRED,
        pending_key=None,
    )


def _ensure_no_blocked_members(community, user):
    member_ids = Membership.objects.filter(community=community).exclude(user=user).values_list("user_id", flat=True)
    if Block.objects.filter(
        Q(blocker=user, blocked_id__in=member_ids)
        | Q(blocked=user, blocker_id__in=member_ids)
    ).exists():
        raise ValidationError("This user cannot join because of an existing block.")


def _notify(recipient, actor, message):
    Notification.objects.create(
        recipient=recipient,
        actor=actor,
        kind=Notification.Kind.COMMUNITY,
        message=message[:180],
    )


def _broadcast_membership_removed(community_id, user_id):
    channel_layer = get_channel_layer()
    if channel_layer is not None:
        async_to_sync(channel_layer.group_send)(
            f"community_{community_id}",
            {"type": "membership.removed", "user_id": user_id},
        )


def _schedule_membership_removed(community_id, user_id):
    transaction.on_commit(lambda: _broadcast_membership_removed(community_id, user_id))


class CommunityPagePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 50


class CommunityListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CommunitySerializer

    def get_queryset(self):
        return (
            Community.objects.filter(visibility=Community.Visibility.PUBLIC)
            .prefetch_related("memberships")
            .order_by("name")
        )

    @transaction.atomic
    def perform_create(self, serializer):
        community = serializer.save(created_by=self.request.user)
        Membership.objects.create(community=community, user=self.request.user, role=Membership.Role.OWNER)


class CommunityJoinView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses=CommunitySerializer)
    @transaction.atomic
    def post(self, request, pk):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        if community.visibility != Community.Visibility.PUBLIC:
            raise PermissionDenied("Private communities require an invitation.")
        if Membership.objects.filter(community=community, user=request.user).exists():
            return Response(CommunitySerializer(community, context={"request": request}).data)
        _ensure_no_blocked_members(community, request.user)
        Membership.objects.get_or_create(community=community, user=request.user)
        return Response(CommunitySerializer(community, context={"request": request}).data)

    @extend_schema(responses={204: None})
    @transaction.atomic
    def delete(self, request, pk):
        membership = get_object_or_404(
            Membership.objects.select_for_update(),
            community_id=pk,
            user=request.user,
        )
        if membership.role == Membership.Role.OWNER:
            raise PermissionDenied("Transfer ownership before leaving this community.")
        community_id = membership.community_id
        membership.delete()
        _schedule_membership_removed(community_id, request.user.id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyCommunitiesView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MembershipSerializer

    def get_queryset(self):
        return (
            Membership.objects.filter(user=self.request.user)
            .select_related("community")
            .prefetch_related("community__memberships")
        )


class CommunityMessageListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CommunityMessageSerializer

    def get_community(self):
        community = get_object_or_404(Community, pk=self.kwargs["community_id"])
        if not Membership.objects.filter(community=community, user=self.request.user).exists():
            raise PermissionDenied("Join this community to view its conversation.")
        return community

    def get_queryset(self):
        return (
            CommunityMessage.objects.filter(community=self.get_community())
            .select_related("sender")
            .order_by("-created_at")[:200]
        )

    def perform_create(self, serializer):
        community = self.get_community()
        message = serializer.save(community=community, sender=self.request.user)
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer

        async_to_sync(get_channel_layer().group_send)(
            f"community_{community.id}",
            {"type": "community.message", "message": CommunityMessageSerializer(message).data},
        )


class CommunityMemberCheckView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        responses=inline_serializer(
            name="CommunityMembershipResponse",
            fields={"isMember": serializers.BooleanField()},
        )
    )
    def get(self, request, pk):
        return Response({"isMember": Membership.objects.filter(community_id=pk, user=request.user).exists()})


class CommunityDeleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        community = get_object_or_404(
            Community,
            pk=pk,
            memberships__user=request.user,
            memberships__role=Membership.Role.OWNER,
        )
        community.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunitySettingsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=CommunitySettingsSerializer, responses=CommunitySerializer)
    @transaction.atomic
    def patch(self, request, pk):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        _require_owner(community, request.user)
        serializer = CommunitySettingsSerializer(community, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        if community.visibility == Community.Visibility.PUBLIC:
            _expire_invitations(
                CommunityInvitation.objects.filter(
                    community=community,
                    invitee__isnull=True,
                    status=CommunityInvitation.Status.PENDING,
                )
            )
            CommunityInvitation.objects.filter(
                community=community,
                invitee__isnull=True,
                status=CommunityInvitation.Status.PENDING,
            ).update(status=CommunityInvitation.Status.REVOKED, pending_key=None)
        community = Community.objects.prefetch_related("memberships").get(pk=community.pk)
        return Response(CommunitySerializer(community, context={"request": request}).data)


class CommunityMembersView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CommunityMemberSerializer
    pagination_class = CommunityPagePagination

    def get_queryset(self):
        community = get_object_or_404(Community, pk=self.kwargs["pk"])
        if not Membership.objects.filter(community=community, user=self.request.user).exists():
            raise PermissionDenied("Join this community to view its members.")
        query = self.request.query_params.get("q", "").strip()
        if len(query) > 80:
            raise ValidationError({"q": "Search must be 80 characters or fewer."})
        queryset = Membership.objects.filter(community=community).select_related("user", "user__profile")
        if query:
            queryset = queryset.filter(
                Q(user__username__icontains=query) | Q(user__profile__display_name__icontains=query)
            )
        return queryset.order_by("joined_at", "user__username")


class CommunityInviteCandidatesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        community = get_object_or_404(Community, pk=pk)
        _require_manager(community, request.user)
        query = request.query_params.get("q", "").strip()
        if len(query) > 80:
            raise ValidationError({"q": "Search must be 80 characters or fewer."})
        if len(query) < 2:
            return Response([])

        _expire_invitations(CommunityInvitation.objects.filter(community=community))
        member_ids = set(Membership.objects.filter(community=community).values_list("user_id", flat=True))
        pending_ids = set(
            CommunityInvitation.objects.filter(
                community=community,
                status=CommunityInvitation.Status.PENDING,
                invitee__isnull=False,
            ).values_list("invitee_id", flat=True)
        )
        accepted_connections = ConnectionRequest.objects.filter(
            Q(sender=request.user) | Q(recipient=request.user),
            status=ConnectionRequest.Status.ACCEPTED,
        ).values_list("sender_id", "recipient_id")
        connection_ids = {
            user_id for pair in accepted_connections for user_id in pair if user_id != request.user.id
        }
        people = (
            User.objects.filter(is_active=True, email_verified=True)
            .filter(
                Q(profile__visibility="public")
                | Q(profile__visibility="connections", id__in=connection_ids)
                | Q(id__in=member_ids)
                | Q(id__in=pending_ids)
            )
            .exclude(id=request.user.id)
            .filter(Q(username__icontains=query) | Q(profile__display_name__icontains=query))
            .select_related("profile")
            .order_by("username")
        )[:30]
        candidates = list(people)
        candidate_ids = {person.id for person in candidates}
        community_member_ids = member_ids | {request.user.id}
        block_pairs = Block.objects.filter(
            Q(blocker_id__in=community_member_ids, blocked_id__in=candidate_ids)
            | Q(blocked_id__in=community_member_ids, blocker_id__in=candidate_ids)
        ).values_list("blocker_id", "blocked_id")
        blocked_ids = {
            candidate_id
            for first_id, second_id in block_pairs
            for candidate_id in (first_id, second_id)
            if candidate_id in candidate_ids
        }
        pending_invitations = {
            invitation.invitee_id: invitation.id
            for invitation in CommunityInvitation.objects.filter(
                community=community,
                status=CommunityInvitation.Status.PENDING,
                invitee_id__in=candidate_ids,
            )
        }
        results = []
        for person in candidates:
            is_member = person.id in member_ids
            if person.id in blocked_ids and not is_member:
                continue
            profile = getattr(person, "profile", None)
            results.append(
                {
                    "id": person.id,
                    "username": person.username,
                    "display_name": getattr(profile, "display_name", ""),
                    "bio": getattr(profile, "bio", ""),
                    "status": "member" if is_member else "pending" if person.id in pending_invitations else "available",
                    "invitation_id": pending_invitations.get(person.id),
                }
            )
        return Response(CommunityInviteCandidateSerializer(results, many=True).data)


class CommunityInvitationsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "community_invites"

    def get(self, request, pk):
        community = get_object_or_404(Community, pk=pk)
        _require_manager(community, request.user)
        _expire_invitations(CommunityInvitation.objects.filter(community=community))
        invitations = (
            CommunityInvitation.objects.filter(community=community, status=CommunityInvitation.Status.PENDING)
            .select_related("community", "inviter", "invitee")
        )
        paginator = CommunityPagePagination()
        page = paginator.paginate_queryset(invitations, request, view=self)
        return paginator.get_paginated_response(CommunityInvitationSerializer(page, many=True).data)

    @extend_schema(request=CommunityInvitationCreateSerializer, responses=CommunityInvitationSerializer)
    @transaction.atomic
    def post(self, request, pk):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        _require_manager(community, request.user)
        serializer = CommunityInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitee = get_object_or_404(
            User,
            pk=serializer.validated_data["invitee_id"],
            is_active=True,
            email_verified=True,
        )
        if invitee == request.user:
            raise ValidationError({"invitee_id": "You cannot invite yourself."})
        if Membership.objects.filter(community=community, user=invitee).exists():
            return Response({"detail": "This user is already a community member."}, status=status.HTTP_409_CONFLICT)
        _ensure_no_blocked_members(community, invitee)
        _expire_invitations(
            CommunityInvitation.objects.filter(community=community, invitee=invitee)
        )
        if CommunityInvitation.objects.filter(
            community=community,
            invitee=invitee,
            status=CommunityInvitation.Status.PENDING,
        ).exists():
            return Response({"detail": "A pending invitation already exists."}, status=status.HTTP_409_CONFLICT)
        try:
            with transaction.atomic():
                invitation = CommunityInvitation.objects.create(
                    community=community,
                    inviter=request.user,
                    invitee=invitee,
                    expires_at=timezone.now() + INVITATION_LIFETIME,
                )
        except IntegrityError:
            return Response({"detail": "A pending invitation already exists."}, status=status.HTTP_409_CONFLICT)
        _notify(invitee, request.user, f"{request.user.username} invited you to {community.name}.")
        return Response(CommunityInvitationSerializer(invitation).data, status=status.HTTP_201_CREATED)


class CommunityInvitationInboxView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CommunityInvitationSerializer
    pagination_class = CommunityPagePagination

    def get_queryset(self):
        invitations = CommunityInvitation.objects.filter(
            invitee=self.request.user,
            status=CommunityInvitation.Status.PENDING,
        )
        _expire_invitations(invitations)
        return invitations.filter(expires_at__gt=timezone.now()).select_related("community", "inviter", "invitee")


class CommunityInvitationResponseView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses=CommunityInvitationSerializer)
    @transaction.atomic
    def post(self, request, pk, action):
        invitation = get_object_or_404(
            CommunityInvitation.objects.select_for_update().select_related("community", "inviter", "invitee"),
            pk=pk,
            invitee=request.user,
            invitee__isnull=False,
        )
        if invitation.status != CommunityInvitation.Status.PENDING:
            return Response({"detail": "This invitation is no longer available."}, status=status.HTTP_409_CONFLICT)
        if invitation.expires_at <= timezone.now():
            invitation.status = CommunityInvitation.Status.EXPIRED
            invitation.save(update_fields=("status", "pending_key"))
            return Response({"detail": "This invitation has expired."}, status=status.HTTP_410_GONE)
        if action == "accept":
            if Membership.objects.filter(community=invitation.community, user=request.user).exists():
                return Response({"detail": "You are already a member of this community."}, status=status.HTTP_409_CONFLICT)
            _ensure_no_blocked_members(invitation.community, request.user)
            Membership.objects.create(community=invitation.community, user=request.user)
            invitation.status = CommunityInvitation.Status.ACCEPTED
            invitation.accepted_at = timezone.now()
            invitation.save(update_fields=("status", "accepted_at", "pending_key"))
            _notify(
                invitation.inviter,
                request.user,
                f"{request.user.username} accepted your invitation to {invitation.community.name}.",
            )
            return Response(CommunitySerializer(invitation.community, context={"request": request}).data)
        if action == "decline":
            invitation.status = CommunityInvitation.Status.DECLINED
            invitation.save(update_fields=("status", "pending_key"))
            _notify(
                invitation.inviter,
                request.user,
                f"{request.user.username} declined your invitation to {invitation.community.name}.",
            )
            return Response(CommunityInvitationSerializer(invitation).data)
        raise ValidationError({"action": "Choose accept or decline."})


class CommunityInvitationCancelView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={204: None})
    @transaction.atomic
    def delete(self, request, pk):
        invitation = get_object_or_404(
            CommunityInvitation.objects.select_for_update().select_related("community"),
            pk=pk,
        )
        if invitation.inviter_id != request.user.id:
            _require_manager(invitation.community, request.user)
        if invitation.status != CommunityInvitation.Status.PENDING:
            return Response({"detail": "This invitation is no longer pending."}, status=status.HTTP_409_CONFLICT)
        if invitation.expires_at <= timezone.now():
            invitation.status = CommunityInvitation.Status.EXPIRED
            invitation.save(update_fields=("status", "pending_key"))
            return Response({"detail": "This invitation has expired."}, status=status.HTTP_410_GONE)
        invitation.status = CommunityInvitation.Status.REVOKED
        invitation.save(update_fields=("status", "pending_key"))
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunityShareLinkView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "community_invites"

    @extend_schema(
        request=None,
        responses=inline_serializer(
            name="CommunityShareLinkResponse",
            fields={
                "url": serializers.URLField(),
                "expires_at": serializers.DateTimeField(allow_null=True),
                "revocable": serializers.BooleanField(),
            },
        ),
    )
    @transaction.atomic
    def post(self, request, pk):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        if community.visibility == Community.Visibility.PUBLIC:
            if not Membership.objects.filter(community=community, user=request.user).exists():
                raise PermissionDenied("Join this community before sharing it.")
            query = urlencode({"community": community.slug})
            return Response(
                {
                    "url": f"{settings.FRONTEND_ORIGIN.rstrip('/')}/communities?{query}",
                    "expires_at": None,
                    "revocable": False,
                }
            )
        _require_manager(community, request.user)

        _expire_invitations(
            CommunityInvitation.objects.filter(
                community=community,
                invitee__isnull=True,
                status=CommunityInvitation.Status.PENDING,
            )
        )
        active_links = CommunityInvitation.objects.select_for_update().filter(
            community=community,
            invitee__isnull=True,
            status=CommunityInvitation.Status.PENDING,
        )
        for invitation in active_links:
            invitation.status = CommunityInvitation.Status.REVOKED
            invitation.save(update_fields=("status", "pending_key"))
        token = secrets.token_urlsafe(32)
        invitation = CommunityInvitation.objects.create(
            community=community,
            inviter=request.user,
            token_digest=hashlib.sha256(token.encode("utf-8")).hexdigest(),
            expires_at=timezone.now() + INVITATION_LIFETIME,
        )
        url = f"{settings.FRONTEND_ORIGIN.rstrip('/')}/communities#invite={quote(token, safe='')}"
        return Response({"url": url, "expires_at": invitation.expires_at, "revocable": True})

    @extend_schema(responses={204: None})
    @transaction.atomic
    def delete(self, request, pk):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        _require_manager(community, request.user)
        _expire_invitations(
            CommunityInvitation.objects.filter(
                community=community,
                invitee__isnull=True,
                status=CommunityInvitation.Status.PENDING,
            )
        )
        active_links = CommunityInvitation.objects.select_for_update().filter(
            community=community,
            invitee__isnull=True,
            status=CommunityInvitation.Status.PENDING,
        )
        for invitation in active_links:
            invitation.status = CommunityInvitation.Status.REVOKED
            invitation.save(update_fields=("status", "pending_key"))
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunityShareInvitationAcceptView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=CommunityInvitationAcceptSerializer, responses=CommunitySerializer)
    @transaction.atomic
    def post(self, request):
        serializer = CommunityInvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        digest = hashlib.sha256(serializer.validated_data["token"].encode("utf-8")).hexdigest()
        invitation = get_object_or_404(
            CommunityInvitation.objects.select_for_update().select_related("community", "inviter"),
            token_digest=digest,
            invitee__isnull=True,
        )
        if invitation.status != CommunityInvitation.Status.PENDING:
            return Response({"detail": "This invitation link is no longer available."}, status=status.HTTP_410_GONE)
        if invitation.expires_at <= timezone.now():
            invitation.status = CommunityInvitation.Status.EXPIRED
            invitation.save(update_fields=("status", "pending_key"))
            return Response({"detail": "This invitation link has expired."}, status=status.HTTP_410_GONE)
        if Membership.objects.filter(community=invitation.community, user=request.user).exists():
            return Response({"detail": "You are already a member of this community."}, status=status.HTTP_409_CONFLICT)
        _ensure_no_blocked_members(invitation.community, request.user)
        Membership.objects.create(community=invitation.community, user=request.user)
        invitation.invitee = request.user
        invitation.status = CommunityInvitation.Status.ACCEPTED
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=("invitee", "status", "accepted_at", "pending_key"))
        _notify(
            invitation.inviter,
            request.user,
            f"{request.user.username} joined {invitation.community.name} from your invite link.",
        )
        return Response(CommunitySerializer(invitation.community, context={"request": request}).data)


class CommunityMemberManagementView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=CommunityMemberRoleSerializer, responses=CommunityMemberSerializer)
    @transaction.atomic
    def patch(self, request, pk, user_id):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        _require_owner(community, request.user)
        member = get_object_or_404(
            Membership.objects.select_for_update().select_related("user"),
            community=community,
            user_id=user_id,
        )
        if member.role == Membership.Role.OWNER:
            raise PermissionDenied("Transfer ownership to change the owner's role.")
        serializer = CommunityMemberRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_role = serializer.validated_data["role"]
        if member.role != new_role:
            member.role = new_role
            member.save(update_fields=("role",))
            role_label = "moderator" if new_role == Membership.Role.MODERATOR else "member"
            _notify(
                member.user,
                request.user,
                f"{request.user.username} changed your role in {community.name} to {role_label}.",
            )
        return Response(CommunityMemberSerializer(member).data)

    @extend_schema(responses={204: None})
    @transaction.atomic
    def delete(self, request, pk, user_id):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        manager = _require_manager(community, request.user)
        member = get_object_or_404(
            Membership.objects.select_for_update().select_related("user"),
            community=community,
            user_id=user_id,
        )
        if member.role == Membership.Role.OWNER:
            raise PermissionDenied("Transfer ownership before removing the owner.")
        if member.user_id == request.user.id:
            raise PermissionDenied("Use Leave Community to remove yourself.")
        if manager.role == Membership.Role.MODERATOR and member.role != Membership.Role.MEMBER:
            raise PermissionDenied("Moderators can only remove regular members.")
        member.delete()
        _notify(member.user, request.user, f"{request.user.username} removed you from {community.name}.")
        _schedule_membership_removed(community.id, member.user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunityOwnershipTransferView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=TransferCommunityOwnershipSerializer, responses=CommunitySerializer)
    @transaction.atomic
    def post(self, request, pk):
        community = get_object_or_404(Community.objects.select_for_update(), pk=pk)
        owner = _require_owner(community, request.user)
        serializer = TransferCommunityOwnershipSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_owner = get_object_or_404(
            Membership.objects.select_for_update().select_related("user"),
            community=community,
            user_id=serializer.validated_data["user_id"],
        )
        if new_owner.user_id == request.user.id:
            raise ValidationError({"user_id": "You are already the community owner."})
        owner.role = Membership.Role.MEMBER
        owner.save(update_fields=("role",))
        new_owner.role = Membership.Role.OWNER
        new_owner.save(update_fields=("role",))
        _notify(new_owner.user, request.user, f"You are now the owner of {community.name}.")
        _notify(request.user, new_owner.user, f"You transferred ownership of {community.name}.")
        community = Community.objects.prefetch_related("memberships").get(pk=community.pk)
        return Response(CommunitySerializer(community, context={"request": request}).data)
