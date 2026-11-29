"""Hut postcard jokes follow the scored Sambuca tally."""

import datetime
from decimal import Decimal
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from custom_user.models import CustomUser
from .models import Competition, SambucaEntry, SkiWeekCampaign
from .postcard_jokes import hydration_line, joke_for, scored_sips, title_for, upheld_lookup


class PostcardJokeTests(TestCase):
    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "drill_instructor.tasks.post_workout_comment.delay",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.lena = CustomUser.objects.create_user(email="lena@joke.test", password="test-pw", first_name="Lena")
        self.mats = CustomUser.objects.create_user(email="mats@joke.test", password="test-pw", first_name="Mats")
        self.competition = Competition.objects.create(
            owner=self.lena, name="Skiwoche",
            start_date=datetime.date(2026, 2, 8), end_date=datetime.date(2026, 2, 14),
        )
        self.mats.my_competitions.add(self.competition)
        self.campaign = SkiWeekCampaign.objects.create(
            competition=self.competition, enabled=True, resort_name="Zermatt",
            timezone="Europe/Zurich", day_cutoff_hour=5,
        )
        self.day = datetime.date(2026, 2, 9)

    def _sip(self, user, amount, kind="sambuca", day=None):
        return SambucaEntry.objects.create(
            campaign=self.campaign, user=user, kind=kind, amount=amount,
            resort_day=day or self.day, logged_at=timezone.now(),
        )

    def test_titles_stay_kind_and_follow_the_day_count(self):
        self.assertEqual(title_for(0, "en"), "Sambuca Rookie")
        self.assertEqual(title_for(2, "en"), "First-Glass Diplomat")
        self.assertEqual(title_for(4, "de"), "Grappa-Gate-Überlebende")
        self.assertEqual(title_for(6, "en"), "Hut Legend")
        self.assertNotIn("shame", title_for(8, "en").lower())

    def test_counts_split_today_from_the_week_and_the_hut(self):
        self._sip(self.lena, 2)
        self._sip(self.lena, 3, day=datetime.date(2026, 2, 10))
        self._sip(self.mats, 4)
        self._sip(self.lena, 1, kind="water")
        joke = joke_for(self.campaign, self.lena, self.day, "en")
        self.assertEqual(joke["day"], 2)
        self.assertEqual(joke["week"], 5)
        self.assertEqual(joke["group"], 6)
        self.assertEqual(joke["water"], 1)
        self.assertEqual(joke["title"], "First-Glass Diplomat")
        self.assertIn("2 today", joke["line"])
        self.assertIn("5 this week", joke["line"])
        self.assertIn("the hut 6", joke["line"])
        self.assertIn("good intentions", joke["hydration"])
        self.assertNotIn("coach", joke["caption"].lower())

    def test_german_hydration_and_an_empty_glass(self):
        self.assertIn("Schnee", hydration_line(2, 0, "de"))
        self.assertIn("vernünftig", hydration_line(1, 2, "de"))
        joke = joke_for(self.campaign, self.mats, self.day, "de")
        self.assertEqual(joke["title"], "Sambuca-Greenhorn")
        self.assertIn("0 heute", joke["line"])

    def test_upheld_cards_are_ignored_once_the_relation_exists(self):
        kept = self._sip(self.lena, 2)
        struck = self._sip(self.lena, 9)
        qs = SambucaEntry.objects.filter(campaign=self.campaign, kind="sambuca")
        self.assertIsNone(upheld_lookup(SambucaEntry))
        self.assertEqual(scored_sips(qs).count(), 2)

        class Rel:
            def get_accessor_name(self):
                return "yellow_cards"

        with mock.patch.object(SambucaEntry._meta, "related_objects", [Rel()]):
            lookup = upheld_lookup(SambucaEntry)
        self.assertEqual(lookup, {"yellow_cards__status": "upheld"})
        self.assertEqual(kept.amount, 2)
        self.assertEqual(struck.amount, 9)
