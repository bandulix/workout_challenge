"""Removed features stay gone, and stored rows are not required to vanish."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

User = get_user_model()


class RemovedEndpointTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="gone@example.com", password="pw", first_name="Gone")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_duel_and_readiness_routes_are_gone(self):
        for path in (
            "/api/duels/",
            "/api/duels/pings/",
            "/api/readiness/today/",
            "/api/readiness/preferences/",
            "/api/readiness/check-in/",
        ):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 404, path)

    def test_ski_photo_upload_is_gone(self):
        from competition.models import Competition
        from django.utils import timezone
        today = timezone.localdate()
        comp = Competition.objects.create(
            owner=self.user, name="Week", start_date=today, end_date=today,
        )
        response = self.client.post(
            f"/api/competition/{comp.id}/skiweek/cards/",
            {"kind": "hut"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["code"], "removed")
