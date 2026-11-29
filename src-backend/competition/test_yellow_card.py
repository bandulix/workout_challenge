"""Yellow cards: half the group, rounded up, drops a Sambuca from the score."""

import datetime
from decimal import Decimal
from unittest import mock
from zoneinfo import ZoneInfo

from django.test import TestCase
from rest_framework.test import APIClient

from custom_user.models import CustomUser
from drill_instructor.models import DrillInstructorConfig, DrillInstructorMessage, DrillInstructorPersona
from .models import YELLOW_CARD_OPEN_HOURS, Competition, SambucaYellowCard, SkiWeekCampaign
from .skiweek import daily_amounts, log_sip, sambuca_points_by_user
from .stats import get_competition_stats
from .yellow_card import (
    FALLBACK_VERDICT,
    SkiWeekError,
    acknowledge,
    card_deadline,
    expire_due_cards,
    post_verdict,
    raise_card,
    votes_needed,
)

ZURICH = ZoneInfo("Europe/Zurich")
NOW = datetime.datetime(2026, 2, 9, 21, 0, tzinfo=ZURICH)


def _at(hour, minute=0):
    return datetime.datetime(2026, 2, 9, hour, minute, tzinfo=ZURICH)


class YellowCardTests(TestCase):
    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "drill_instructor.tasks.post_workout_comment.delay",
            "custom_user.models.verify_email.apply_async",
            "competition.yellow_card.timezone.now",
        ):
            patcher = mock.patch(target, return_value=NOW)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.lena = CustomUser.objects.create_user(email="lena@card.test", password="test-pw", first_name="Lena")
        self.mats = CustomUser.objects.create_user(email="mats@card.test", password="test-pw", first_name="Mats")
        self.noor = CustomUser.objects.create_user(email="noor@card.test", password="test-pw", first_name="Noor")
        self.ida = CustomUser.objects.create_user(email="ida@card.test", password="test-pw", first_name="Ida")
        self.competition = Competition.objects.create(
            owner=self.lena, name="Skiwoche", start_date=datetime.date(2026, 2, 8), end_date=datetime.date(2026, 2, 14),
        )
        for person in (self.mats, self.noor, self.ida):
            person.my_competitions.add(self.competition)
        self.campaign = SkiWeekCampaign.objects.create(
            competition=self.competition, enabled=True, resort_name="Zermatt",
            timezone="Europe/Zurich", day_cutoff_hour=5, points_per_sambuca=Decimal("5.00"),
        )
        persona = DrillInstructorPersona.objects.create(name="Hut Coach", system_prompt="Short.", language="en")
        DrillInstructorConfig.objects.create(competition=self.competition, persona=persona, enabled=True, send_push_on_activity=False)

    def _sip(self, user, amount=1):
        return log_sip(self.campaign, user, amount=amount, when=_at(18))

    def test_threshold_rounds_half_up_for_odd_bases(self):
        self.assertEqual(YELLOW_CARD_OPEN_HOURS, 24)
        self.assertEqual(votes_needed(1), 1)
        self.assertEqual(votes_needed(2), 1)
        self.assertEqual(votes_needed(3), 2)
        self.assertEqual(votes_needed(4), 2)
        self.assertEqual(votes_needed(5), 3)

    def test_a_group_of_three_voters_needs_two_and_the_raiser_counts(self):
        # Four members. Mats is accused, so the base is Lena, Noor and Ida: 3, threshold 2.
        entry = self._sip(self.mats)
        card = raise_card(self.campaign, self.lena, entry.id, reason="The glass never moved.")
        self.assertEqual(card.status, SambucaYellowCard.STATUS_OPEN)
        self.assertEqual(card.votes.count(), 1)
        self.assertIn("yellow card", DrillInstructorMessage.objects.latest("id").body)
        upheld = acknowledge(self.campaign, self.noor, card.id)
        self.assertEqual(upheld.status, SambucaYellowCard.STATUS_UPHELD)
        with self.assertRaises(SkiWeekError) as caught:
            acknowledge(self.campaign, self.ida, card.id)
        self.assertEqual(caught.exception.code, "closed")

    def test_five_voters_need_three(self):
        extra = [
            CustomUser.objects.create_user(email=f"p{n}@card.test", password="test-pw", first_name=f"P{n}")
            for n in (1, 2)
        ]
        for person in extra:
            person.my_competitions.add(self.competition)
        entry = self._sip(self.mats)
        card = raise_card(self.campaign, self.lena, entry.id)
        acknowledge(self.campaign, self.noor, card.id)
        card.refresh_from_db()
        self.assertEqual(card.status, SambucaYellowCard.STATUS_OPEN)
        acknowledge(self.campaign, self.ida, card.id)
        card.refresh_from_db()
        self.assertEqual(card.status, SambucaYellowCard.STATUS_UPHELD)

    def test_one_other_member_is_enough_on_their_own(self):
        small = Competition.objects.create(
            owner=self.lena, name="Pair", start_date=datetime.date(2026, 2, 8), end_date=datetime.date(2026, 2, 14),
        )
        self.mats.my_competitions.add(small)
        campaign = SkiWeekCampaign.objects.create(
            competition=small, enabled=True, resort_name="Zermatt",
            timezone="Europe/Zurich", day_cutoff_hour=5, points_per_sambuca=Decimal("5.00"),
        )
        entry = log_sip(campaign, self.mats, amount=1, when=_at(18))
        card = raise_card(campaign, self.lena, entry.id)
        self.assertEqual(card.status, SambucaYellowCard.STATUS_UPHELD)

    def test_you_cannot_card_yourself_or_vote_twice_or_open_two_cards(self):
        entry = self._sip(self.mats)
        own = self._sip(self.lena)
        with self.assertRaises(SkiWeekError) as caught:
            raise_card(self.campaign, self.lena, own.id)
        self.assertEqual(caught.exception.code, "self")
        card = raise_card(self.campaign, self.lena, entry.id)
        with self.assertRaises(SkiWeekError) as again:
            raise_card(self.campaign, self.noor, entry.id)
        self.assertEqual(again.exception.code, "exists")
        with self.assertRaises(SkiWeekError) as voted:
            acknowledge(self.campaign, self.lena, card.id)
        self.assertEqual(voted.exception.code, "voted")
        with self.assertRaises(SkiWeekError) as accused:
            acknowledge(self.campaign, self.mats, card.id)
        self.assertEqual(accused.exception.code, "accused")

    def test_an_open_card_expires_and_the_points_stay(self):
        entry = self._sip(self.mats, amount=2)
        card = raise_card(self.campaign, self.lena, entry.id)
        card.closes_at = NOW - datetime.timedelta(minutes=1)
        card.save(update_fields=["closes_at"])
        self.assertEqual(expire_due_cards(NOW)["expired"], 1)
        card.refresh_from_db()
        self.assertEqual(card.status, SambucaYellowCard.STATUS_EXPIRED)
        with self.assertRaises(SkiWeekError) as caught:
            acknowledge(self.campaign, self.noor, card.id)
        self.assertEqual(caught.exception.code, "closed")
        self.assertEqual(sambuca_points_by_user(self.competition.id)["per_user"][self.mats.id], Decimal("10.00"))
        later = card_deadline(self.campaign, datetime.datetime(2026, 2, 14, 20, 0, tzinfo=ZURICH))
        self.assertLess(later, datetime.datetime(2026, 2, 14, 20, 0, tzinfo=ZURICH) + datetime.timedelta(hours=24))

    def test_an_upheld_card_removes_those_points_from_the_leaderboard(self):
        dropped = self._sip(self.mats, amount=2)
        self._sip(self.mats, amount=1)
        card = raise_card(self.campaign, self.lena, dropped.id)
        acknowledge(self.campaign, self.noor, card.id)
        points = sambuca_points_by_user(self.competition.id)["per_user"][self.mats.id]
        self.assertEqual(points, Decimal("5.00"))
        totals = dict(daily_amounts(self.campaign, datetime.date(2026, 2, 9), "sambuca"))
        self.assertEqual(totals[self.mats.id], 1)
        stats = get_competition_stats(self.competition.id)
        row = next(item for item in stats["leaderboard"]["individual"] if item["id"] == self.mats.id)
        self.assertEqual(row["sambuca_points"], 5.0)

    def test_a_failed_coach_still_calls_them_a_verraeter(self):
        entry = self._sip(self.mats)
        card = raise_card(self.campaign, self.lena, entry.id)
        acknowledge(self.campaign, self.noor, card.id)
        def boom(_name):
            raise RuntimeError("down")

        message = post_verdict(card.id, generator=boom)
        self.assertIn("Verräter", message.body)
        self.assertIn("Mats", message.body)
        self.assertIn("Verräter", FALLBACK_VERDICT)

        kept = self._sip(self.noor)
        other = raise_card(self.campaign, self.lena, kept.id)
        acknowledge(self.campaign, self.ida, other.id)
        with mock.patch("drill_instructor.llm_client.generate_message", return_value=(None, "no key")):
            fallback = post_verdict(other.id)
        self.assertIn("Verräter", fallback.body)
        self.assertIn("Noor", fallback.body)

        plain = self._sip(self.ida)
        third = raise_card(self.campaign, self.lena, plain.id)
        acknowledge(self.campaign, self.noor, third.id)
        spoken = post_verdict(third.id, generator=lambda name: f"{name}, you charming Verräter, the hut saw that.")
        self.assertIn("charming Verräter", spoken.body)

    def test_http_refuses_a_self_card_and_a_second_vote(self):
        entry = self._sip(self.mats)
        own = self._sip(self.lena)
        client = APIClient()
        client.force_authenticate(self.lena)
        refused = client.post(f"/api/competition/{self.competition.id}/skiweek/sips/{own.id}/yellow/", {"reason": "me"}, format="json")
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(refused.data["code"], "self")
        raised = client.post(
            f"/api/competition/{self.competition.id}/skiweek/sips/{entry.id}/yellow/",
            {"reason": "Too tidy."},
            format="json",
        )
        self.assertEqual(raised.status_code, 201)
        card_id = next(row["card"]["id"] for row in raised.data["today"]["sips"] if row["card"])
        again = client.post(f"/api/competition/{self.competition.id}/skiweek/yellow/{card_id}/ack/", format="json")
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.data["code"], "voted")
