"""Readiness HTTP routes are gone. Stored rows are left alone."""

from django.test import TestCase
from rest_framework.test import APIClient

from custom_user.models import CustomUser


class ReadinessApiTests(TestCase):
    def setUp(self):
        self.athlete = CustomUser.objects.create_user(
            "one@example.com", "password", first_name="One",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.athlete)

    def test_readiness_routes_are_gone(self):
        for path in (
            "/api/readiness/today/",
            "/api/readiness/preferences/",
            "/api/readiness/check-in/",
            "/api/readiness/data/",
            "/api/readiness/notice/ack/",
        ):
            self.assertEqual(self.client.get(path).status_code, 404, path)
