import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from .models import Block, ConnectionRequest


@pytest.mark.django_db
def test_blocked_people_are_hidden_and_cannot_be_blocked_again_with_error():
    owner = User.objects.create_user(email="owner@example.com", username="owner", password="long-password-123")
    blocked = User.objects.create_user(email="blocked@example.com", username="blocked", password="long-password-123")
    Block.objects.create(blocker=owner, blocked=blocked)
    client = APIClient()
    client.force_authenticate(owner)
    people = client.get(reverse("user-directory"))
    assert people.status_code == 200
    assert blocked.id not in {person["id"] for person in people.data}
    response = client.post(reverse("blocks"), {"user_id": owner.id}, format="json")
    assert response.status_code == 400


@pytest.mark.django_db
def test_directory_respects_profile_visibility_and_existing_connections():
    viewer = User.objects.create_user(email="viewer@example.com", username="viewer", password="long-password-123")
    private = User.objects.create_user(email="private@example.com", username="private", password="long-password-123")
    private.profile.visibility = "private"
    private.profile.save(update_fields=("visibility",))
    connections_only = User.objects.create_user(
        email="circle@example.com", username="circle", password="long-password-123"
    )
    connections_only.profile.visibility = "connections"
    connections_only.profile.save(update_fields=("visibility",))
    ConnectionRequest.objects.create(sender=viewer, recipient=connections_only, status="accepted")

    client = APIClient()
    client.force_authenticate(viewer)
    response = client.get(reverse("user-directory"))
    result_ids = {person["id"] for person in response.data}
    assert private.id not in result_ids
    assert connections_only.id in result_ids
