"""Tests for the 48-hour cooperative Squad Boost model, evaluator, and API."""

import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from competition.models import Award, Competition, Points, SquadBoost
from workouts.models import Workout

User = get_user_model()


class SquadBoostTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com", password="pw", first_name="Alex", username="alex",
        )
        self.mate_a = User.objects.create_user(
            email="matea@example.com", password="pw", first_name="Sam", username="sam",
        )
        self.mate_b = User.objects.create_user(
            email="mateb@example.com", password="pw", first_name="Jordan", username="jordan",
        )
        self.outsider = User.objects.create_user(
            email="out@example.com", password="pw", first_name="Out", username="outsider",
        )
        today = timezone.localdate()
        self.competition = Competition.objects.create(
            owner=self.owner,
            name="Spring Push",
            start_date=today - datetime.timedelta(days=5),
            end_date=today + datetime.timedelta(days=20),
        )
        self.mate_a.my_competitions.add(self.competition)
        self.mate_b.my_competitions.add(self.competition)

        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.url = f"/api/competition/{self.competition.id}/squad-boost/"

    def test_non_member_gets_404(self):
        outsider_client = APIClient()
        outsider_client.force_authenticate(self.outsider)
        self.assertEqual(outsider_client.get(self.url).status_code, 404)
        self.assertEqual(outsider_client.post(self.url, {}, format="json").status_code, 404)

    def test_get_empty_state_returns_defaults_and_can_launch(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIsNone(body["active"])
        self.assertTrue(body["can_launch"])
        self.assertEqual(body["participant_count"], 3)
        self.assertEqual(body["defaults"]["target_members"], 3)
        self.assertEqual(body["defaults"]["min_minutes"], 20)
        self.assertEqual(body["defaults"]["duration_hours"], 48)

    def test_launch_and_reject_overlapping_boost(self):
        res = self.client.post(
            self.url,
            {"target_members": 2, "min_minutes": 20, "reward_points": 15, "reward_shield": True},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data["status"], "active")
        self.assertEqual(data["target_members"], 2)
        self.assertEqual(data["min_minutes"], 20)
        self.assertEqual(data["completed_count"], 0)
        self.assertFalse(data["unlocked"])
        self.assertTrue(data["reward_shield"])

        # Overlapping launch is rejected with 409
        dup = self.client.post(self.url, {}, format="json")
        self.assertEqual(dup.status_code, 409)

    def test_qualifying_workouts_track_progress_and_unlock_rewards(self):
        now = timezone.now()
        boost = SquadBoost.objects.create(
            competition=self.competition,
            created_by=self.owner,
            target_members=2,
            min_minutes=20,
            starts_at=now - datetime.timedelta(hours=1),
            ends_at=now + datetime.timedelta(hours=47),
            reward_points=15,
            reward_shield=True,
        )

        # Short workout (10 min) does not qualify
        Workout.objects.create(
            user=self.owner,
            sport_type="Run",
            start_datetime=now,
            duration=datetime.timedelta(minutes=10),
            intensity_category=2,
        )
        # Steps never qualify even if long
        Workout.objects.create(
            user=self.owner,
            sport_type="Steps",
            start_datetime=now,
            duration=datetime.timedelta(minutes=45),
            steps=10000,
        )
        # Outsider workout never counts
        Workout.objects.create(
            user=self.outsider,
            sport_type="Run",
            start_datetime=now,
            duration=datetime.timedelta(minutes=30),
            intensity_category=2,
        )

        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["active"]["completed_count"], 0)
        self.assertFalse(res.json()["active"]["user_completed"])

        # Owner logs qualifying 25-min workout -> 1 of 2
        w1 = Workout.objects.create(
            user=self.owner,
            sport_type="Run",
            start_datetime=now,
            duration=datetime.timedelta(minutes=25),
            intensity_category=2,
        )
        # Second qualifying workout by SAME user still counts as 1 unique crew member
        Workout.objects.create(
            user=self.owner,
            sport_type="Ride",
            start_datetime=now + datetime.timedelta(minutes=30),
            duration=datetime.timedelta(minutes=40),
            intensity_category=2,
        )
        res = self.client.get(self.url)
        active = res.json()["active"]
        self.assertEqual(active["completed_count"], 1)
        self.assertEqual(active["remaining_members"], 1)
        self.assertEqual(active["progress_percent"], 50)
        self.assertTrue(active["user_completed"])
        self.assertFalse(active["unlocked"])

        # Mate A logs qualifying 20-min workout -> unlocks Squad Boost!
        w2 = Workout.objects.create(
            user=self.mate_a,
            sport_type="WeightTraining",
            start_datetime=now + datetime.timedelta(minutes=5),
            duration=datetime.timedelta(minutes=20),
            intensity_category=2,
        )
        boost.refresh_from_db()
        self.assertIsNotNone(boost.unlocked_at)

        res = self.client.get(self.url)
        active = res.json()["active"]
        self.assertEqual(active["status"], "unlocked")
        self.assertTrue(active["unlocked"])
        self.assertEqual(active["completed_count"], 2)
        self.assertEqual(active["progress_percent"], 100)

        # Bonus award points were granted idempotently once per qualifying member
        award = Award.objects.get(competition=self.competition, name=f"Squad Boost #{boost.id}")
        pts = Points.objects.filter(award=award)
        self.assertEqual(pts.count(), 2)
        self.assertEqual({p.workout_id for p in pts}, {w1.id, w2.id})
        for p in pts:
            self.assertEqual(int(p.points_capped), 15)

        # Calling GET again does not duplicate points
        self.client.get(self.url)
        self.assertEqual(Points.objects.filter(award=award).count(), 2)

    def test_validation_rejects_invalid_inputs(self):
        bad = self.client.post(self.url, {"target_members": 0}, format="json")
        self.assertEqual(bad.status_code, 400)
        bad_min = self.client.post(self.url, {"min_minutes": 2}, format="json")
        self.assertEqual(bad_min.status_code, 400)
        bad_pts = self.client.post(self.url, {"reward_points": 999}, format="json")
        self.assertEqual(bad_pts.status_code, 400)
