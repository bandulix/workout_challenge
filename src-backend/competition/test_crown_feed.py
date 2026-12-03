"""Yesterday's crown becomes one feed post, with a streak line and a new portrait."""

import datetime
from decimal import Decimal
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from competition.crown_feed import (
    KING_STYLES,
    choose_style,
    crown_streak,
    ensure_crown_post,
)
from competition.models import (
    Competition,
    CrownFeedPost,
    SambucaCrown,
    SambucaSettlement,
    SkiWeekCampaign,
)
from custom_user.models import CustomUser
from drill_instructor.models import DrillInstructorConfig, DrillInstructorMessage, DrillInstructorPersona


def _silence(test):
    for target in (
        "competition.scorer.trigger_recalc_points",
        "drill_instructor.tasks.post_workout_comment.delay",
        "custom_user.models.verify_email.apply_async",
    ):
        patcher = mock.patch(target)
        patcher.start()
        test.addCleanup(patcher.stop)


class CrownFeedTests(TestCase):
    def setUp(self):
        _silence(self)
        self.lena = CustomUser.objects.create_user(email="lena@crown.test", password="pw", first_name="Lena")
        self.mats = CustomUser.objects.create_user(email="mats@crown.test", password="pw", first_name="Mats")
        start = datetime.date(2026, 2, 8)
        self.competition = Competition.objects.create(
            owner=self.lena, name="Skiwoche", start_date=start, end_date=start + datetime.timedelta(days=6),
        )
        self.mats.my_competitions.add(self.competition)
        self.campaign = SkiWeekCampaign.objects.create(
            competition=self.competition, enabled=True, resort_slug="zermatt", resort_name="Zermatt",
            latitude=Decimal("46.02"), longitude=Decimal("7.75"), timezone="Europe/Zurich", day_cutoff_hour=5,
        )
        persona = DrillInstructorPersona.objects.create(
            name="Crown Coach", system_prompt="Short.", language="en",
        )
        DrillInstructorConfig.objects.create(competition=self.competition, enabled=True, persona=persona)

    def _settle(self, day, users, count):
        settlement = SambucaSettlement.objects.create(
            campaign=self.campaign, resort_day=day, winning_count=count,
        )
        for user in users:
            SambucaCrown.objects.create(settlement=settlement, user=user)
        return settlement

    def test_streak_counts_ties_and_resets_after_a_gap(self):
        self._settle(datetime.date(2026, 2, 8), [self.lena, self.mats], 2)
        self._settle(datetime.date(2026, 2, 9), [self.lena, self.mats], 2)
        self.assertEqual(crown_streak(self.campaign, self.lena.id, datetime.date(2026, 2, 9)), 2)
        self.assertEqual(crown_streak(self.campaign, self.mats.id, datetime.date(2026, 2, 9)), 2)
        self._settle(datetime.date(2026, 2, 11), [self.lena], 1)
        self.assertEqual(crown_streak(self.campaign, self.lena.id, datetime.date(2026, 2, 11)), 1)
        self._settle(datetime.date(2026, 2, 12), [self.lena], 1)
        self._settle(datetime.date(2026, 2, 13), [self.lena], 1)
        self._settle(datetime.date(2026, 2, 14), [self.lena], 1)
        self.assertEqual(crown_streak(self.campaign, self.lena.id, datetime.date(2026, 2, 14)), 4)
        post = ensure_crown_post(
            SambucaSettlement.objects.get(campaign=self.campaign, resort_day=datetime.date(2026, 2, 14)),
            painter=lambda paths, prompt: None,
        )
        body = DrillInstructorMessage.objects.get(pk=post.message_id).body
        self.assertIn("Platinum", body)
        self.assertTrue(post.style.startswith("platinum"))

    def test_feed_post_is_once_per_day_and_names_a_streak(self):
        self.lena.profile_picture.save("lena.png", SimpleUploadedFile("lena.png", b"png-bytes"), save=True)
        self._settle(datetime.date(2026, 2, 8), [self.lena], 1)
        second = self._settle(datetime.date(2026, 2, 9), [self.lena], 1)
        seen = {}
        png = b"\x89PNG\r\n\x1a\ncrown"

        def painter(paths, prompt):
            seen["prompt"] = prompt
            return png

        post = ensure_crown_post(second, painter=painter)
        again = ensure_crown_post(second, painter=lambda paths, prompt: b"other")
        self.assertEqual(post.pk, again.pk)
        self.assertEqual(CrownFeedPost.objects.filter(campaign=self.campaign).count(), 1)
        self.assertEqual(
            DrillInstructorMessage.objects.filter(config__competition=self.competition).count(), 1,
        )
        message = DrillInstructorMessage.objects.get(pk=post.message_id)
        self.assertIn("Two nights", message.body)
        self.assertIn("Lena", message.body)
        self.assertTrue(message.image)
        self.assertIn(post.style, message.image.name)
        self.assertNotIn("coach", seen["prompt"].lower())
        self.assertIn("no extra people", seen["prompt"])

    def test_missing_profile_picture_still_posts_the_line(self):
        settlement = self._settle(datetime.date(2026, 2, 8), [self.lena], 1)
        called = {"n": 0}

        def painter(paths, prompt):
            called["n"] += 1
            return b"png"

        post = ensure_crown_post(settlement, painter=painter)
        message = DrillInstructorMessage.objects.get(pk=post.message_id)
        self.assertIn("yesterday's crown", message.body)
        self.assertFalse(message.image)
        self.assertEqual(called["n"], 0)

    def test_a_failed_image_model_keeps_the_feed_line(self):
        self.lena.profile_picture.save("lena.png", SimpleUploadedFile("lena.png", b"png-bytes"), save=True)
        settlement = self._settle(datetime.date(2026, 2, 8), [self.lena], 1)
        post = ensure_crown_post(settlement, painter=lambda paths, prompt: None)
        message = DrillInstructorMessage.objects.get(pk=post.message_id)
        self.assertIn("Lena", message.body)
        self.assertFalse(message.image)

    def test_gallery_is_the_last_three_resort_days_for_members_only(self):
        from django.utils import timezone
        from rest_framework.test import APIClient

        from competition.crown_feed import crown_gallery

        noor = CustomUser.objects.create_user(email="noor@crown.test", password="pw", first_name="Noor")
        noor.my_competitions.add(self.competition)
        self._settle(datetime.date(2026, 2, 11), [self.lena, self.mats], 2)
        self._settle(datetime.date(2026, 2, 10), [self.lena, noor], 2)
        message = DrillInstructorMessage.objects.create(
            config=self.competition.drill_instructor,
            kind=DrillInstructorMessage.KIND_SKIWEEK,
            body="Lena and Mats wore yesterday's crown.",
        )
        message.image.save("crown.png", SimpleUploadedFile("crown.png", b"png"), save=True)
        CrownFeedPost.objects.create(
            campaign=self.campaign, resort_day=datetime.date(2026, 2, 11),
            style="disco", message_id=message.pk,
        )
        CrownFeedPost.objects.create(
            campaign=self.campaign, resort_day=datetime.date(2026, 2, 10),
            style="alpine", message_id=None,
        )
        other = Competition.objects.create(
            owner=self.lena, name="Other", start_date=datetime.date(2026, 2, 8),
            end_date=datetime.date(2026, 2, 14),
        )
        other_week = SkiWeekCampaign.objects.create(
            competition=other, enabled=True, resort_slug="st-anton", resort_name="St. Anton",
            latitude=Decimal("47.1"), longitude=Decimal("10.2"), timezone="Europe/Zurich",
        )
        CrownFeedPost.objects.create(
            campaign=other_week, resort_day=datetime.date(2026, 2, 11), style="pirate",
        )
        noor.my_competitions.remove(self.competition)
        moment = timezone.make_aware(datetime.datetime(2026, 2, 12, 16, 0), datetime.timezone.utc)
        # 16:00 UTC is 17:00 in Zurich, still 12 February.
        rows = crown_gallery(self.campaign, now=moment)
        self.assertEqual([row["resort_day"] for row in rows], ["2026-02-11", "2026-02-10", "2026-02-09"])
        self.assertEqual([champ["name"] for champ in rows[0]["champions"]], ["Lena", "Mats"])
        self.assertEqual(rows[0]["style"], "disco")
        self.assertIn(f"/message/{message.pk}/picture/", rows[0]["image"])
        self.assertEqual([champ["name"] for champ in rows[1]["champions"]], ["Lena"])
        self.assertIsNone(rows[1]["image"])
        self.assertEqual(rows[1]["style"], "alpine")
        self.assertEqual(rows[2]["champions"], [])
        self.assertIsNone(rows[2]["image"])
        client = APIClient()
        client.force_authenticate(self.mats)
        with mock.patch("django.utils.timezone.now", return_value=moment):
            response = client.get(f"/api/competition/{self.competition.id}/skiweek/crowns/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["days"][0]["style"], "disco")
        stranger = CustomUser.objects.create_user(email="out@crown.test", password="pw")
        client.force_authenticate(stranger)
        denied = client.get(f"/api/competition/{self.competition.id}/skiweek/crowns/")
        self.assertEqual(denied.status_code, 404)

    def test_style_never_repeats_the_previous_day(self):
        from competition.crown_feed import PLATINUM_STYLES
        self.assertTrue(all(choose_style("medieval")[0] != "medieval" for _ in range(20)))
        self.assertIn(choose_style("")[0], {slug for slug, _text in KING_STYLES})
        platinum = {slug for slug, _text in PLATINUM_STYLES}
        self.assertTrue(all(
            choose_style("platinum-ice", platinum=True)[0] != "platinum-ice" for _ in range(12)
        ))
        self.assertIn(choose_style("", platinum=True)[0], platinum)

    def test_three_nights_is_platinum_for_the_holder_and_the_portrait(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.utils import timezone

        from competition.crown_feed import crown_marks, crown_streak
        from competition.stats import get_competition_stats

        self.lena.profile_picture.save("lena.png", SimpleUploadedFile("lena.png", b"png-bytes"), save=True)
        self._settle(datetime.date(2026, 2, 9), [self.lena], 1)
        self._settle(datetime.date(2026, 2, 10), [self.lena], 1)
        third = self._settle(datetime.date(2026, 2, 11), [self.lena, self.mats], 2)
        seen = {}

        def painter(paths, prompt):
            seen["prompt"] = prompt
            return b"\x89PNG\r\n\x1a\ncrown"

        post = ensure_crown_post(third, painter=painter)
        self.assertTrue(post.style.startswith("platinum"))
        self.assertIn("platinum", seen["prompt"].lower())
        self.assertIn("no coach", seen["prompt"].lower())
        self.assertNotIn("gold crown", seen["prompt"].lower())
        body = DrillInstructorMessage.objects.get(pk=post.message_id).body
        self.assertIn("Platinum", body)
        self.assertIn("Lena", body)
        self.assertNotIn("Mats", body)
        marks = crown_marks(self.campaign, datetime.date(2026, 2, 11))
        self.assertEqual(marks[self.lena.id], "platinum")
        self.assertEqual(marks[self.mats.id], "crown")
        self._settle(datetime.date(2026, 2, 13), [self.lena], 1)
        self.assertEqual(crown_streak(self.campaign, self.lena.id, datetime.date(2026, 2, 13)), 1)
        moment = timezone.make_aware(datetime.datetime(2026, 2, 12, 16, 0), datetime.timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=moment):
            stats = get_competition_stats(self.competition.id)
        rows = {row["id"]: row for row in stats["leaderboard"]["individual"]}
        self.assertEqual(rows[self.lena.id]["crown"], "platinum")
        self.assertEqual(rows[self.mats.id]["crown"], "crown")
