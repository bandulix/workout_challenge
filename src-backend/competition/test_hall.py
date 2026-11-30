"""Ended challenges leave the live list. Pictures stay inside the membership."""

import datetime
from decimal import Decimal
from io import BytesIO
from unittest import mock

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from custom_user.models import CustomUser
from drill_instructor.models import DrillInstructorConfig, DrillInstructorMessage, DrillInstructorPersona
from .models import Competition, SkiPhotoCard, SkiWeekCampaign


def _jpeg():
    buf = BytesIO()
    Image.new("RGB", (8, 8), (20, 40, 80)).save(buf, format="JPEG")
    return buf.getvalue()


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class HallTests(TestCase):
    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "drill_instructor.tasks.post_workout_comment.delay",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)
        today = timezone.localdate()
        self.lena = CustomUser.objects.create_user(email="lena@hall.test", password="test-pw", first_name="Lena")
        self.outsider = CustomUser.objects.create_user(email="out@hall.test", password="test-pw", first_name="Otto")
        self.live = Competition.objects.create(
            owner=self.lena, name="Still skiing",
            start_date=today - datetime.timedelta(days=2), end_date=today + datetime.timedelta(days=3),
        )
        self.ended = Competition.objects.create(
            owner=self.lena, name="Last year",
            start_date=today - datetime.timedelta(days=20), end_date=today - datetime.timedelta(days=2),
        )
        self.campaign = SkiWeekCampaign.objects.create(
            competition=self.ended, enabled=True, resort_name="Zermatt", timezone="Europe/Zurich",
            points_per_sambuca=Decimal("5.00"),
        )
        persona = DrillInstructorPersona.objects.create(name="Coach", system_prompt="Short.", language="en")
        self.config = DrillInstructorConfig.objects.create(
            competition=self.ended, persona=persona, enabled=True, send_push_on_activity=False,
        )
        self.lena_client = APIClient()
        self.lena_client.force_authenticate(self.lena)
        self.out_client = APIClient()
        self.out_client.force_authenticate(self.outsider)

    def test_ended_challenges_leave_the_live_list_and_stay_readable(self):
        listed = self.lena_client.get("/api/competition/").json()
        ids = [row["id"] for row in listed]
        self.assertIn(self.live.id, ids)
        self.assertNotIn(self.ended.id, ids)
        archived = self.lena_client.get("/api/hall/archive/").json()["challenges"]
        row = next(item for item in archived if item["id"] == self.ended.id)
        self.assertEqual(row["name"], "Last year")
        self.assertIn("standings", row)
        detail = self.lena_client.get(f"/api/competition/{self.ended.id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["name"], "Last year")
        hidden = self.out_client.get("/api/hall/archive/").json()["challenges"]
        self.assertFalse(any(item["id"] == self.ended.id for item in hidden))
        self.assertEqual(self.out_client.get(f"/api/competition/{self.ended.id}/").status_code, 404)

    def test_photos_are_limited_to_members_including_the_file(self):
        photo = DrillInstructorMessage(
            config=self.config, kind=DrillInstructorMessage.KIND_PHOTO,
            user=self.lena, body="On the hill.",
        )
        photo.image.save("hill.jpg", ContentFile(_jpeg()), save=True)
        edit = DrillInstructorMessage(
            config=self.config, kind=DrillInstructorMessage.KIND_REACTION,
            parent=photo, body="Redrawn.",
        )
        edit.image.save("edit.jpg", ContentFile(_jpeg()), save=True)
        card = SkiPhotoCard.objects.create(
            campaign=self.campaign, user=self.lena, kind="hut",
            resort_day=self.ended.end_date,
        )
        card.result.save("card.jpg", ContentFile(_jpeg()), save=True)
        split = SkiPhotoCard.objects.create(
            campaign=self.campaign, user=self.lena, kind="split",
            resort_day=self.ended.end_date,
        )
        split.source.save("split.jpg", ContentFile(_jpeg()), save=True)

        page = self.lena_client.get("/api/hall/photos/").json()
        kinds = {(row["kind"], row["id"]) for row in page["results"]}
        self.assertIn(("message", photo.id), kinds)
        self.assertIn(("message", edit.id), kinds)
        self.assertIn(("ski", card.id), kinds)
        self.assertIn(("ski", split.id), kinds)
        self.assertEqual(page["results"][0]["competition_id"], self.ended.id)

        own = self.lena_client.get(f"/api/hall/photos/message/{edit.id}/")
        self.assertEqual(own.status_code, 200)
        self.assertTrue(own["Content-Type"].startswith("image/"))
        denied = self.out_client.get(f"/api/hall/photos/message/{edit.id}/")
        self.assertEqual(denied.status_code, 404)
        missing_list = self.out_client.get(f"/api/hall/photos/?competition={self.ended.id}")
        self.assertEqual(missing_list.status_code, 404)
        self.assertEqual(self.out_client.get("/api/hall/photos/").json()["count"], 0)

        stranger = CustomUser.objects.create_user(email="mae@hall.test", password="test-pw", first_name="Mae")
        stranger.my_competitions.add(self.ended)
        mae = APIClient()
        mae.force_authenticate(stranger)
        visible = {(row["kind"], row["id"]) for row in mae.get("/api/hall/photos/").json()["results"]}
        self.assertIn(("ski", card.id), visible)
        self.assertNotIn(("ski", split.id), visible)
        self.assertEqual(mae.get(f"/api/hall/photos/ski/{split.id}/").status_code, 404)
