"""The après meter posts a joke. It never accepts audio."""

import datetime
from decimal import Decimal
from unittest import mock

from django.test import TestCase
from rest_framework.test import APIClient

from custom_user.models import CustomUser
from drill_instructor.models import DrillInstructorConfig, DrillInstructorMessage, DrillInstructorPersona
from .breath_meter import compose_meter_post
from .models import Competition, SkiWeekCampaign


class BreathMeterTests(TestCase):
    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "drill_instructor.tasks.post_workout_comment.delay",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.lena = CustomUser.objects.create_user(email="lena@meter.test", password="test-pw", first_name="Lena")
        self.competition = Competition.objects.create(
            owner=self.lena, name="Skiwoche",
            start_date=datetime.date(2026, 2, 8), end_date=datetime.date(2026, 2, 14),
        )
        SkiWeekCampaign.objects.create(
            competition=self.competition, enabled=True, resort_name="Zermatt",
            latitude=Decimal("46.02"), longitude=Decimal("7.75"), timezone="Europe/Zurich",
        )
        persona = DrillInstructorPersona.objects.create(name="Alpine Coach", system_prompt="Short.", language="en")
        DrillInstructorConfig.objects.create(competition=self.competition, persona=persona, enabled=True)
        self.client = APIClient()
        self.client.force_authenticate(self.lena)

    def test_the_line_is_a_joke_with_the_disclaimer(self):
        text = compose_meter_post("Lena", 0.84, "apres", "en")
        self.assertIn("0.84‰", text)
        self.assertIn("The après has entered the chat.", text)
        self.assertIn("Never drive after drinking.", text)
        self.assertNotIn("safe to drive", text.lower())
        with self.assertRaises(ValueError):
            compose_meter_post("Lena", 0, "apres", "en")
        with self.assertRaises(ValueError):
            compose_meter_post("Lena", 0.4, "sober", "en")

    def test_share_posts_text_and_refuses_a_made_up_verdict(self):
        url = f"/api/competition/{self.competition.id}/skiweek/meter/"
        ok = self.client.post(url, {"reading": 0.84, "verdict": "apres", "lang": "en"}, format="json")
        self.assertEqual(ok.status_code, 201)
        message = DrillInstructorMessage.objects.get(pk=ok.json()["id"])
        self.assertEqual(message.kind, DrillInstructorMessage.KIND_METER)
        self.assertEqual(message.user_id, self.lena.id)
        self.assertIn("Never drive after drinking.", message.body)
        self.assertIsNone(message.image.name if message.image else None)
        denied = self.client.post(url, {"reading": 0.1, "verdict": "safe to drive", "lang": "en"}, format="json")
        self.assertEqual(denied.status_code, 400)
        self.assertEqual(DrillInstructorMessage.objects.filter(kind=DrillInstructorMessage.KIND_METER).count(), 1)
