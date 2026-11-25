from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from .models import Community, CommunityInvitation, CommunityMessage, Membership


class CommunitySerializer(serializers.ModelSerializer):
    member_count = serializers.IntegerField(source="memberships.count", read_only=True)
    is_member = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    is_moderator = serializers.SerializerMethodField()
    my_role = serializers.SerializerMethodField()
    can_manage_members = serializers.SerializerMethodField()

    class Meta:
        model = Community
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "visibility",
            "created_at",
            "member_count",
            "is_member",
            "is_owner",
            "is_moderator",
            "my_role",
            "can_manage_members",
        )
        read_only_fields = (
            "id",
            "created_at",
            "member_count",
            "is_member",
            "is_owner",
            "is_moderator",
            "my_role",
            "can_manage_members",
        )

    def _my_membership(self, community):
        user = self.context["request"].user
        memberships = getattr(community, "_prefetched_objects_cache", {}).get("memberships")
        if memberships is not None:
            return next((membership for membership in memberships if membership.user_id == user.id), None)
        return community.memberships.filter(user=user).first()

    @extend_schema_field(serializers.BooleanField)
    def get_is_member(self, community):
        return self._my_membership(community) is not None

    @extend_schema_field(serializers.BooleanField)
    def get_is_owner(self, community):
        membership = self._my_membership(community)
        return membership is not None and membership.role == Membership.Role.OWNER

    @extend_schema_field(serializers.BooleanField)
    def get_is_moderator(self, community):
        membership = self._my_membership(community)
        return membership is not None and membership.role == Membership.Role.MODERATOR

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_my_role(self, community):
        membership = self._my_membership(community)
        return membership.role if membership else None

    @extend_schema_field(serializers.BooleanField)
    def get_can_manage_members(self, community):
        membership = self._my_membership(community)
        return membership is not None and membership.role in {
            Membership.Role.OWNER,
            Membership.Role.MODERATOR,
        }


class CommunitySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Community
        fields = ("name", "description", "visibility")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Community name cannot be empty.")
        return value

    def validate_description(self, value):
        return value.strip()


class CommunityMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    display_name = serializers.SerializerMethodField()
    bio = serializers.SerializerMethodField()

    class Meta:
        model = Membership
        fields = ("user_id", "username", "display_name", "bio", "role", "joined_at")
        read_only_fields = fields

    def get_display_name(self, membership):
        return getattr(getattr(membership.user, "profile", None), "display_name", "")

    def get_bio(self, membership):
        return getattr(getattr(membership.user, "profile", None), "bio", "")


class CommunityInvitationSerializer(serializers.ModelSerializer):
    community_name = serializers.CharField(source="community.name", read_only=True)
    inviter_username = serializers.CharField(source="inviter.username", read_only=True)
    invitee_username = serializers.SerializerMethodField()

    class Meta:
        model = CommunityInvitation
        fields = (
            "id",
            "community_id",
            "community_name",
            "inviter_username",
            "invitee_username",
            "status",
            "created_at",
            "expires_at",
            "accepted_at",
        )
        read_only_fields = fields

    def get_invitee_username(self, invitation):
        return invitation.invitee.username if invitation.invitee_id else None


class CommunityInviteCandidateSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    display_name = serializers.CharField(allow_blank=True)
    bio = serializers.CharField(allow_blank=True)
    status = serializers.ChoiceField(choices=("available", "member", "pending"))
    invitation_id = serializers.IntegerField(allow_null=True)


class CommunityInvitationCreateSerializer(serializers.Serializer):
    invitee_id = serializers.IntegerField(min_value=1)


class CommunityInvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField(min_length=32, max_length=128)


class CommunityMemberRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=(Membership.Role.MEMBER, Membership.Role.MODERATOR))


class TransferCommunityOwnershipSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(min_value=1)


class CommunityMessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(source="sender.username", read_only=True)

    class Meta:
        model = CommunityMessage
        fields = ("id", "sender_username", "content", "created_at")
        read_only_fields = ("id", "sender_username", "created_at")

    def validate_content(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Message cannot be empty.")
        return value


class MembershipSerializer(serializers.ModelSerializer):
    community = CommunitySerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ("community", "role", "joined_at")
