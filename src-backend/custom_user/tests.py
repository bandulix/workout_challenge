import base64
import datetime
import json
import tempfile
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from competition.models import Competition
from workouts.models import Workout

from .models import CustomUser


# 1x1 transparent PNG - the smallest valid upload for ImageField tests.
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


# The registration throttle reads the Django cache - use LocMem so the
# test doesn't need a running Redis.
@override_settings(
    REGISTRATION_TOKEN="test-invite-token",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class RegistrationInviteGateTests(TestCase):
    """Registration requires the global REGISTRATION_TOKEN - unless the
    signup arrives with a valid competition join code from an invite
    link (the link itself is the invitation)."""

    def setUp(self):
        # User/competition creation triggers welcome-email and
        # point-recalc plumbing that expects a Celery broker - no-op it.
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()

        self.client = APIClient()
        owner = CustomUser.objects.create_user(
            email="owner@example.com",
            password="test-pw",
            first_name="Olivia",
            last_name="",
        )
        today = timezone.localdate()
        self.competition = Competition.objects.create(
            owner=owner,
            name="Invite Cup",
            start_date=today - datetime.timedelta(days=1),
            end_date=today + datetime.timedelta(days=7),
        )

    def _register(self, email, **extra):
        payload = {
            "email": email,
            "first_name": "New",
            "last_name": "User",
            "password": "Sup3r-Secret!Pass",
        }
        payload.update(extra)
        return self.client.post("/api/user/", payload, format="json")

    def test_register_with_valid_token(self):
        response = self._register("a@example.com", invite_token="test-invite-token")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(CustomUser.objects.filter(email="a@example.com").exists())

    def test_register_without_token_or_join_code_fails(self):
        response = self._register("b@example.com")
        self.assertEqual(response.status_code, 400)
        self.assertIn("invite_token", response.json())
        self.assertFalse(CustomUser.objects.filter(email="b@example.com").exists())

    def test_register_with_valid_join_code(self):
        response = self._register("c@example.com", join_code=self.competition.join_code)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(CustomUser.objects.filter(email="c@example.com").exists())

    def test_register_with_invalid_join_code_fails(self):
        response = self._register("d@example.com", join_code="NOPE123456")
        self.assertEqual(response.status_code, 400)
        self.assertIn("invite_token", response.json())
        self.assertFalse(CustomUser.objects.filter(email="d@example.com").exists())

    def test_wrong_token_but_valid_join_code_still_registers(self):
        # The error message must not reveal which of the two was wrong,
        # and a valid join code alone must be sufficient.
        response = self._register(
            "e@example.com",
            invite_token="wrong-token",
            join_code=self.competition.join_code.lower(),  # case-insensitive
        )
        self.assertEqual(response.status_code, 201, response.content)

    def test_error_message_does_not_distinguish_token_from_code(self):
        r1 = self._register("f@example.com", invite_token="wrong-token")
        r2 = self._register("g@example.com", join_code="NOPE123456")
        self.assertEqual(r1.json()["invite_token"], r2.json()["invite_token"])

    @override_settings(REGISTRATION_TOKEN="")
    def test_open_registration_when_no_token_configured(self):
        response = self._register("h@example.com")
        self.assertEqual(response.status_code, 201, response.content)


class RegisterThrottleForwardedForTests(TestCase):
    """X-Forwarded-For is only trusted from the loopback nginx."""

    def test_direct_client_cannot_rotate_xff(self):
        from custom_user.views import RegisterRateThrottle
        throttle = RegisterRateThrottle()
        req = mock.Mock()
        req.META = {
            "REMOTE_ADDR": "203.0.113.9",
            "HTTP_X_FORWARDED_FOR": "198.51.100.1, 10.0.0.1",
        }
        self.assertEqual(throttle.get_cache_key(req, None), "register-throttle:203.0.113.9")

    def test_loopback_proxy_uses_last_xff_hop(self):
        from custom_user.views import RegisterRateThrottle
        throttle = RegisterRateThrottle()
        req = mock.Mock()
        req.META = {
            "REMOTE_ADDR": "127.0.0.1",
            "HTTP_X_FORWARDED_FOR": "198.51.100.1, 203.0.113.9",
        }
        self.assertEqual(throttle.get_cache_key(req, None), "register-throttle:203.0.113.9")


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class ProfilePictureEndpointTests(TestCase):
    """Profile pictures are not public: they are only served through the
    authenticated picture endpoint (to the owner and co-participants) -
    never from the open /media/ path."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()

        self._media_tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._media_tmp.cleanup)
        media_override = override_settings(MEDIA_ROOT=self._media_tmp.name)
        media_override.enable()
        self.addCleanup(media_override.disable)

        self.client = APIClient()
        today = timezone.localdate()
        self.owner = CustomUser.objects.create_user(
            email="owner@example.com", password="test-pw", first_name="Olivia", last_name="",
        )
        self.mate = CustomUser.objects.create_user(
            email="mate@example.com", password="test-pw", first_name="Max", last_name="",
        )
        self.outsider = CustomUser.objects.create_user(
            email="outsider@example.com", password="test-pw", first_name="Otto", last_name="",
        )
        competition = Competition.objects.create(
            owner=self.owner,
            name="Picture Cup",
            start_date=today - datetime.timedelta(days=1),
            end_date=today + datetime.timedelta(days=7),
        )
        self.mate.my_competitions.add(competition)

        self.owner.profile_picture.save(
            "me.png", SimpleUploadedFile("me.png", PNG_1PX, content_type="image/png")
        )
        self.url = f"/api/user/{self.owner.id}/picture/"

    def test_anonymous_gets_401(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_accept_image_star_does_not_406(self):
        # The SPA used to send Accept: image/* on avatar fetches; DRF's
        # JSON renderer does not match that and 406'd every picture.
        self.client.force_authenticate(self.owner)
        response = self.client.get(self.url, HTTP_ACCEPT="image/*")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

    def test_owner_gets_own_picture_via_internal_redirect(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["X-Accel-Redirect"],
            f"/protected-media/{self.owner.profile_picture.name}",
        )
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertIn("private", response["Cache-Control"])

    def test_me_alias_works(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/user/me/picture/")
        self.assertEqual(response.status_code, 200)

    def test_co_participant_gets_picture(self):
        self.client.force_authenticate(self.mate)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_outsider_gets_204(self):
        self.client.force_authenticate(self.outsider)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 204)

    def test_204_when_user_has_no_picture(self):
        self.client.force_authenticate(self.mate)
        response = self.client.get(f"/api/user/{self.mate.id}/picture/")
        self.assertEqual(response.status_code, 204)

    def test_missing_bytes_are_204_not_404(self):
        """ImageField set, file gone: nginx 404 used to be http-probing."""
        from pathlib import Path
        from django.conf import settings

        self.client.force_authenticate(self.owner)
        path = Path(settings.MEDIA_ROOT) / self.owner.profile_picture.name
        path.unlink()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 204)
        avatar = self.client.get(self.url + "?size=avatar")
        self.assertEqual(avatar.status_code, 204)

    def test_payload_uses_authenticated_url(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/user/me/")

        self.assertIn(self.url, response.json()["profile_picture"])
        self.assertNotIn("/media/", response.json()["profile_picture"])

    def test_upload_via_profile_picture_upload(self):
        self.client.force_authenticate(self.mate)
        upload = SimpleUploadedFile("new.png", PNG_1PX, content_type="image/png")

        response = self.client.patch(
            "/api/user/me/", {"profile_picture_upload": upload}, format="multipart"
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.mate.refresh_from_db()
        self.assertTrue(self.mate.profile_picture.name.startswith("profile_pics/"))
        self.assertIn(
            f"/api/user/{self.mate.id}/picture/",
            response.json()["profile_picture"],
        )


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class UserListPrivacyTests(TestCase):
    """Co-participants appear on GET /api/user/ for team pickers, but
    their email, staff flag, and provider tokens must not."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()
        self.client = APIClient()
        today = timezone.localdate()
        self.owner = CustomUser.objects.create_user(
            email="priv-owner@example.com", password="test-pw", first_name="Pat", last_name="Owner",
            is_staff=True,
        )
        self.mate = CustomUser.objects.create_user(
            email="priv-mate@example.com", password="test-pw", first_name="Mel", last_name="Secret",
        )
        self.mate.garmin_email = "garmin-secret@example.com"
        self.mate.health_user_id = "ow-secret-uuid"
        self.mate.health_last_synced_at = timezone.now()
        self.mate.save()
        competition = Competition.objects.create(
            owner=self.owner, name="Privacy Cup",
            start_date=today, end_date=today + datetime.timedelta(days=7),
        )
        self.mate.my_competitions.add(competition)

    def test_list_hides_other_users_email_and_staff(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/user/")
        self.assertEqual(response.status_code, 200)
        by_id = {row["id"]: row for row in response.json()}
        me = by_id[self.owner.id]
        other = by_id[self.mate.id]
        self.assertEqual(me["email"], "priv-owner@example.com")
        self.assertTrue(me["is_staff"])
        self.assertNotIn("email", other)
        self.assertNotIn("is_staff", other)
        self.assertNotIn("garmin_email", other)
        self.assertNotIn("last_name", other)
        self.assertNotIn("health_user_id", other)
        self.assertNotIn("health_last_synced_at", other)
        self.assertNotIn("health_public_url", other)
        self.assertEqual(other["first_name"], "Mel")

    def test_cannot_patch_health_identity_or_sync_stamp(self):
        self.client.force_authenticate(self.mate)
        original_stamp = self.mate.health_last_synced_at
        response = self.client.patch(
            f"/api/user/{self.mate.id}/",
            {
                "health_user_id": "stolen-ow-uuid",
                "health_last_synced_at": "2000-01-01T00:00:00Z",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.mate.refresh_from_db()
        self.assertEqual(self.mate.health_user_id, "ow-secret-uuid")
        self.assertEqual(self.mate.health_last_synced_at, original_stamp)

    def test_retrieve_other_user_is_forbidden(self):
        # Athlete cards must not use GET /api/user/:id (PII). Co-participants
        # are listed, but object GET/PATCH/DELETE is owner-only.
        self.client.force_authenticate(self.owner)
        response = self.client.get(f"/api/user/{self.mate.id}/")
        self.assertEqual(response.status_code, 403)

    def test_cannot_patch_or_delete_another_participant(self):
        self.client.force_authenticate(self.owner)
        patch = self.client.patch(
            f"/api/user/{self.mate.id}/",
            {"first_name": "Hijacked", "email": "stolen@example.com"},
            format="json",
        )
        self.assertEqual(patch.status_code, 403)
        delete = self.client.delete(f"/api/user/{self.mate.id}/")
        self.assertEqual(delete.status_code, 403)
        self.mate.refresh_from_db()
        self.assertEqual(self.mate.first_name, "Mel")
        self.assertEqual(self.mate.email, "priv-mate@example.com")


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class ResetStravaTests(TestCase):
    """The Strava reset is the repair path for a broken connection: it
    wipes the whole connection state (including the cached access token
    and the sync timestamp) but keeps the user logged in."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()

        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            email="runner@example.com", password="test-pw", first_name="Rita", last_name="",
        )
        self.user.strava_refresh_token = "gAAAAAencrypted"
        self.user.strava_athlete_id = 123456
        self.user.strava_last_synced_at = timezone.now()
        self.user.save()
        cache.set(f"strava_access_token_{self.user.id}", "cached-access-token", 3600)

    def test_anonymous_gets_401(self):
        response = self.client.post("/api/strava/reset/")
        self.assertEqual(response.status_code, 401)

    def test_reset_clears_everything(self):
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/strava/reset/")

        self.assertEqual(response.status_code, 200, response.content)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.strava_refresh_token)
        self.assertIsNone(self.user.strava_athlete_id)
        self.assertIsNone(self.user.strava_last_synced_at)
        self.assertIsNone(cache.get(f"strava_access_token_{self.user.id}"))


class MapStravaSportTypeTests(TestCase):
    """Strava adds sport types faster than we support them (e.g.
    Basketball, Cricket, Dance, Padel, Physical Therapy, Volleyball in
    2026). Workout.sport_type choices are not DB-enforced, so unknown
    values must be mapped to 'Workout' before they reach the table -
    a verbatim unknown type crashes the frontend's label lookups."""

    def test_known_types_pass_through(self):
        from .strava import _map_sport_type
        self.assertEqual(_map_sport_type("Run"), "Run")
        self.assertEqual(_map_sport_type("Pickleball"), "Pickleball")
        self.assertEqual(_map_sport_type("Basketball"), "Basketball")
        self.assertEqual(_map_sport_type("MuayThai"), "MuayThai")
        self.assertEqual(_map_sport_type("Workout"), "Workout")
        self.assertEqual(_map_sport_type("AlpineSki"), "AlpineSki")
        self.assertEqual(_map_sport_type("Ski"), "AlpineSki")
        self.assertEqual(_map_sport_type("DownhillSkiing"), "AlpineSki")
        self.assertEqual(_map_sport_type("Snowboard"), "Snowboard")

    def test_unknown_types_fall_back_to_workout(self):
        from .strava import _map_sport_type
        for unknown in ("Quidditch", "UnderwaterHockey", "", None):
            with self.subTest(unknown=unknown):
                self.assertEqual(_map_sport_type(unknown), "Workout")


# DRF throttling and the Garmin MFA state read the Django cache - use
# LocMem so the tests don't need a running Redis.
@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class GarminMfaLinkTests(TestCase):
    """Garmin forces an email/SMS code on many accounts (non-disableable
    on health watches). The link flow is two-step: password -> mfa_token
    (SSO state in cache), then code -> linked."""

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="mfa@example.com", password="pw123456", is_verified=True)
        self.api = APIClient()
        self.api.force_authenticate(self.user)

    @staticmethod
    def _fake_client(needs_mfa):
        """Stand-in for garminconnect.Garmin positioned after login()."""
        import requests

        client = mock.Mock()
        inner = client.client
        inner._mfa_session = requests.Session()
        inner._mfa_session.cookies.set("SSO", "cookie-value", domain=".garmin.com")
        inner._mfa_flow = "ios"
        inner._mfa_method = "email"
        inner._mfa_login_params = {"clientId": "x"}
        inner._mfa_post_headers = {"User-Agent": "x"}
        inner._mfa_service_url = "https://connect.garmin.com"
        inner._widget_last_resp = None
        inner.login.return_value = ("needs_mfa" if needs_mfa else None, None)
        inner.dumps.return_value = "token-blob-json"
        client.login.return_value = ("needs_mfa" if needs_mfa else None, None)
        client.client = inner
        return client

    def test_password_step_returns_mfa_token_and_caches_state(self):
        from . import garmin
        with mock.patch.object(garmin, "_new_client", return_value=self._fake_client(True)):
            with self.assertRaises(garmin.GarminMfaRequired) as ctx:
                garmin.login_and_get_tokens("mfa@example.com", "pw")
        exc = ctx.exception
        self.assertTrue(exc.mfa_token)
        self.assertEqual(exc.method, "email")
        state = cache.get(garmin.MFA_CACHE_PREFIX + exc.mfa_token)
        self.assertIsNotNone(state)
        self.assertEqual(state["flow"], "ios")
        self.assertEqual(state["cookies"], {"SSO": "cookie-value"})

    def test_complete_mfa_restores_session_and_returns_tokens(self):
        from . import garmin
        with mock.patch.object(garmin, "_new_client", return_value=self._fake_client(True)):
            with self.assertRaises(garmin.GarminMfaRequired) as ctx:
                garmin.login_and_get_tokens("mfa@example.com", "pw")
        token = ctx.exception.mfa_token

        restored = self._fake_client(True)
        with mock.patch.object(garmin, "_new_client", return_value=restored):
            blob, email = garmin.complete_mfa_login(token, " 123456 ")
        self.assertEqual(blob, "token-blob-json")
        self.assertEqual(email, "mfa@example.com")
        # Code is stripped, resume happened on a session with the cookies.
        restored.resume_login.assert_called_once_with(None, "123456")
        inner = restored.client
        self.assertEqual(inner._mfa_flow, "ios")
        self.assertEqual(inner._mfa_session.cookies.get("SSO"), "cookie-value")
        # One-shot: the state is gone after a successful completion.
        self.assertIsNone(cache.get(garmin.MFA_CACHE_PREFIX + token))

    def test_complete_mfa_with_expired_token_fails_clearly(self):
        from . import garmin
        with self.assertRaisesRegex(garmin.GarminAuthError, "expired"):
            garmin.complete_mfa_login("no-such-token", "123456")

    def test_view_two_step_flow(self):
        from . import garmin
        client = self._fake_client(True)
        with mock.patch.object(garmin, "_new_client", return_value=client), \
             mock.patch.object(garmin.sync_garmin, "delay") as sync_delay:
            res = self.api.post("/api/garmin/link/", {"email": "mfa@example.com", "password": "pw"},
                                format="json", secure=True)
            self.assertEqual(res.status_code, 200, res.content)
            self.assertTrue(res.data["mfa_required"])
            self.assertIn("mfa_token", res.data)
            self.assertFalse(CustomUser.objects.get(pk=self.user.pk).garmin_tokens_enc)

            res = self.api.post("/api/garmin/link/mfa/",
                                {"mfa_token": res.data["mfa_token"], "mfa_code": "123456"},
                                format="json", secure=True)
            self.assertEqual(res.status_code, 200, res.content)
            self.assertIn("Successfully linked", res.data["message"])
            sync_delay.assert_called_once()

        self.user.refresh_from_db()
        self.assertEqual(self.user.garmin_email, "mfa@example.com")
        self.assertTrue(self.user.garmin_tokens_enc)
        self.assertEqual(self.user.activity_source, "garmin")

    def test_view_rejects_expired_mfa_token(self):
        res = self.api.post("/api/garmin/link/mfa/",
                            {"mfa_token": "stale", "mfa_code": "123456"}, format="json", secure=True)
        self.assertEqual(res.status_code, 400)
        self.assertIn("expired", res.data["message"])


class MapGarminSportTypeTests(TestCase):
    """Garmin typeKeys are exact-matched; the watch's plain 'Cardio'
    profile ships as ``cardio`` (older firmware) or ``indoor_cardio``
    (newer) - both are cardio gym work, not a generic 'Workout'."""

    def test_cardio_profiles_map_to_hiit(self):
        from .garmin import map_sport_type
        for key in ("cardio", "CARDIO", "indoor_cardio", "hiit"):
            with self.subTest(key=key):
                self.assertEqual(
                    map_sport_type({"activityType": {"typeKey": key}}),
                    "HighIntensityIntervalTraining",
                )

    def test_unknown_type_logs_and_falls_back(self):
        # The fallback itself is by design - but it must be visible in
        # the logs, otherwise renamed/new Garmin profiles degrade
        # silently (exactly how the cardio gap went unnoticed).
        from .garmin import map_sport_type
        with self.assertLogs("custom_user.garmin", level="INFO") as logs:
            self.assertEqual(
                map_sport_type({"activityType": {"typeKey": "underwater_hockey"}}),
                "Workout",
            )
        self.assertIn("unmapped activity type", "\n".join(logs.output))


# DRF throttling and the Strava access-token cache read the Django cache
# - use LocMem so the tests don't need a running Redis.
@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class ActivitySourceTests(TestCase):
    """One activity source per user: the same physical activity usually
    exists in both ecosystems (recorded on a Garmin watch, auto-synced
    to Strava), so syncing both providers would double every workout."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()

        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            email="both@example.com", password="test-pw", first_name="Bo", last_name="",
        )

    def _link_strava(self):
        self.user.strava_refresh_token = "gAAAAAencrypted"
        self.user.strava_athlete_id = 4242
        self.user.save()

    def _link_garmin(self):
        self.user.garmin_email = "both@example.com"
        self.user.garmin_tokens_enc = "gAAAAAencrypted"
        self.user.save()

    # ---- source resolution -------------------------------------------

    def test_nothing_linked(self):
        self.assertIsNone(self.user.get_activity_source())

    def test_only_strava_linked(self):
        self._link_strava()
        self.assertEqual(self.user.get_activity_source(), "strava")

    def test_only_garmin_linked_with_stale_strava_choice(self):
        # Stale stored choice from an earlier Strava link must not
        # matter while Strava is unlinked.
        self._link_garmin()
        self.user.activity_source = "strava"
        self.user.save()
        self.assertEqual(self.user.get_activity_source(), "garmin")

    def test_both_linked_explicit_choice_wins(self):
        self._link_strava()
        self._link_garmin()
        self.user.activity_source = "garmin"
        self.user.save()
        self.assertEqual(self.user.get_activity_source(), "garmin")

    def test_both_linked_without_choice_falls_back_to_strava(self):
        # Legacy rows predate the selector: Strava was the only
        # integration back then.
        self._link_strava()
        self._link_garmin()
        self.assertEqual(self.user.get_activity_source(), "strava")

    # ---- sync task guards ---------------------------------------------

    def test_strava_task_skips_when_garmin_selected(self):
        from .strava import sync_strava
        self._link_strava()
        self._link_garmin()
        self.user.activity_source = "garmin"
        self.user.save()

        result = sync_strava(user__id=self.user.id)
        self.assertEqual(result.get("skipped"), "strava is not the selected activity source")

    def test_garmin_task_skips_when_strava_selected(self):
        from .garmin import sync_garmin
        self._link_strava()
        self._link_garmin()
        self.user.activity_source = "strava"
        self.user.save()

        result = sync_garmin(user__id=self.user.id)
        self.assertEqual(result.get("skipped"), "garmin is not the selected activity source")

    # ---- manual sync view guards ---------------------------------------

    def test_strava_sync_view_blocked_when_garmin_selected(self):
        self._link_strava()
        self._link_garmin()
        self.user.activity_source = "garmin"
        self.user.save()
        self.client.force_authenticate(self.user)

        response = self.client.get("/api/strava/sync/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Garmin", response.json()["message"])

    def test_garmin_sync_view_blocked_when_strava_selected(self):
        self._link_strava()
        self._link_garmin()
        self.user.activity_source = "strava"
        self.user.save()
        self.client.force_authenticate(self.user)

        response = self.client.get("/api/garmin/sync/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Strava", response.json()["message"])


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class CrossProviderDuplicateGuardTests(TestCase):
    """The syncs must never create a second row for an activity that is
    already in the DB from the other provider (or a manual entry)."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()

        self.user = CustomUser.objects.create_user(
            email="dedup@example.com", password="test-pw", first_name="Dee", last_name="",
        )
        self.other_user = CustomUser.objects.create_user(
            email="someoneelse@example.com", password="test-pw", first_name="Sam", last_name="",
        )
        self.start = timezone.now().replace(microsecond=0) - datetime.timedelta(hours=5)
        self.duration = datetime.timedelta(minutes=30)
        self.existing = Workout.objects.create(
            user=self.user,
            sport_type="Run",
            start_datetime=self.start,
            duration=self.duration,
            intensity_category=2,
            strava_id=987654,
        )

    def test_matches_same_user_within_tolerance(self):
        from workouts.models import find_duplicate_workout
        found = find_duplicate_workout(
            self.user,
            self.start + datetime.timedelta(minutes=7),
            self.duration - datetime.timedelta(minutes=3),
        )
        self.assertEqual(found, self.existing)

    def test_ignores_other_users_and_distant_times(self):
        from workouts.models import find_duplicate_workout
        self.assertIsNone(find_duplicate_workout(self.other_user, self.start, self.duration))
        self.assertIsNone(find_duplicate_workout(
            self.user, self.start + datetime.timedelta(minutes=25), self.duration))

    def test_provider_rows_are_not_their_own_duplicates(self):
        from workouts.models import find_duplicate_workout
        # The Strava sync must not treat a Strava-sourced row as a
        # cross-provider duplicate of itself (id-based de-dup handles
        # that path); the Garmin sync must treat it as one.
        self.assertIsNone(find_duplicate_workout(self.user, self.start, self.duration, provider="strava"))
        self.assertEqual(
            find_duplicate_workout(self.user, self.start, self.duration, provider="garmin"),
            self.existing,
        )

    def test_garmin_sync_skips_duplicate_from_strava(self):
        from .garmin import _sync_user_activities
        activity = {
            "activityId": 112233,
            "activityType": {"typeKey": "running"},
            "startTimeGMT": self.start.isoformat().replace("+00:00", "Z"),
            "duration": self.duration.total_seconds(),
            "distance": 8000,
            "calories": 400,
        }
        client = mock.Mock()
        client.get_activities_by_date.return_value = [activity]

        with mock.patch("custom_user.garmin.get_client_for_user", return_value=client):
            result = _sync_user_activities(self.user)

        self.assertEqual(result["created"], 0)
        # Linking garmin_id and filling blank distance/kcal counts as an
        # update (same pattern as Health Connect), not a pure skip.
        self.assertEqual(result["updated"], 1)
        self.assertEqual(result["duplicates_skipped"], 0)
        self.assertEqual(Workout.objects.filter(user=self.user).count(), 1)
        self.existing.refresh_from_db()
        self.assertEqual(self.existing.garmin_id, "112233")
        self.assertEqual(float(self.existing.distance), 8.0)

    def test_garmin_sync_never_imports_step_summaries(self):
        """All-day step records are not workouts: they must be skipped -
        and a previously imported one must be removed again on the next
        sync (steps are the separate 'Steps' sport type, gated per goal
        by count_steps_as_walks)."""
        from .garmin import _sync_user_activities
        steps_activity = {
            "activityId": 445566,
            "activityType": {"typeKey": "steps"},
            "startTimeGMT": self.start.isoformat().replace("+00:00", "Z"),
            "duration": self.duration.total_seconds(),
        }
        client = mock.Mock()
        client.get_activities_by_date.return_value = [steps_activity]

        with mock.patch("custom_user.garmin.get_client_for_user", return_value=client):
            result = _sync_user_activities(self.user)
        self.assertEqual(result["created"], 0)
        self.assertEqual(result["removed"], 0)
        self.assertFalse(Workout.objects.filter(garmin_id="445566").exists())

        # Simulate a junk row imported before the filter existed - the
        # next sync must delete it (keeping the user's other rows).
        junk = Workout.objects.create(
            user=self.user, sport_type="Workout", start_datetime=self.start,
            duration=self.duration, intensity_category=1, garmin_id="445566",
        )
        with mock.patch("custom_user.garmin.get_client_for_user", return_value=client):
            result = _sync_user_activities(self.user)
        self.assertEqual(result["removed"], 1)
        self.assertFalse(Workout.objects.filter(pk=junk.pk).exists())
        self.assertTrue(Workout.objects.filter(pk=self.existing.pk).exists())

    def test_garmin_sync_still_imports_real_stepper_workouts(self):
        """The skip list must not catch actual workouts with 'step' in
        the type (stair stepper)."""
        from .garmin import _sync_user_activities
        # Distinct start time: the class fixture Run at self.start would
        # otherwise trip the cross-provider duplicate guard.
        stepper_start = self.start - datetime.timedelta(hours=26)
        stepper = {
            "activityId": 778899,
            "activityType": {"typeKey": "stair_stepper"},
            "startTimeGMT": stepper_start.isoformat().replace("+00:00", "Z"),
            "duration": self.duration.total_seconds(),
        }
        client = mock.Mock()
        client.get_activities_by_date.return_value = [stepper]

        with mock.patch("custom_user.garmin.get_client_for_user", return_value=client):
            result = _sync_user_activities(self.user)
        self.assertEqual(result["created"], 1)
        workout = Workout.objects.get(garmin_id="778899")
        self.assertEqual(workout.sport_type, "StairStepper")

    def test_strava_sync_skips_duplicate_from_manual_entry(self):
        from . import strava as strava_module
        from workouts.models import Workout as WorkoutModel

        manual = WorkoutModel.objects.create(
            user=self.user,
            sport_type="Run",
            start_datetime=self.start + datetime.timedelta(minutes=2),
            duration=self.duration,
            intensity_category=2,
        )
        self.user.strava_refresh_token = "gAAAAAencrypted"
        self.user.save()
        cache.set(f"strava_access_token_{self.user.id}", "cached-token", 3600)

        activity = {
            "id": 246810,
            "sport_type": "Run",
            "start_date": (self.start + datetime.timedelta(minutes=5)).isoformat(),
            "moving_time": self.duration.total_seconds(),
            "distance": 8000,
        }
        list_response = mock.Mock()
        list_response.status_code = 200
        list_response.json.return_value = [activity]

        monitor = mock.Mock()
        monitor.ok_workout_requests.return_value = True

        with mock.patch.object(strava_module, "strava_api_monitor", monitor), \
                mock.patch.object(strava_module.requests, "get", return_value=list_response) as mock_get:
            result = strava_module.sync_strava(user__id=self.user.id)

        self.assertEqual(result["new_activities"], 0)
        self.assertEqual(result["duplicates_skipped"], 1)
        # Only the activities LIST was fetched - the duplicate never
        # cost an activity-details request.
        self.assertEqual(mock_get.call_count, 1)
        manual.refresh_from_db()
        self.assertEqual(str(manual.strava_id), "246810")
        self.assertTrue(WorkoutModel.objects.filter(pk=manual.pk).exists())

    def test_strava_sync_continues_after_a_malformed_activity(self):
        """A missing start/duration on one Strava row used to abort the
        rest of that user's import (the exception escaped the page loop)."""
        from . import strava as strava_module
        from workouts.models import Workout as WorkoutModel

        self.user.strava_refresh_token = "gAAAAAencrypted"
        self.user.save()
        cache.set(f"strava_access_token_{self.user.id}", "cached-token", 3600)

        broken = {"id": 1, "sport_type": "Run", "distance": 1000}
        good = {
            "id": 2,
            "sport_type": "Run",
            "start_date": self.start.isoformat(),
            "elapsed_time": 1800,
            "distance": 5000,
        }
        list_response = mock.Mock()
        list_response.status_code = 200
        list_response.json.return_value = [broken, good]
        detail_response = mock.Mock()
        detail_response.status_code = 200
        detail_response.json.return_value = {"calories": 400, "average_heartrate": 140, "average_watts": 0}

        monitor = mock.Mock()
        monitor.ok_workout_requests.return_value = True

        def fake_get(url, **kwargs):
            if "athlete/activities" in url:
                return list_response
            return detail_response

        with mock.patch.object(strava_module, "strava_api_monitor", monitor), \
                mock.patch.object(strava_module.requests, "get", side_effect=fake_get):
            result = strava_module.sync_strava(user__id=self.user.id)

        self.assertEqual(result["new_activities"], 1)
        self.assertTrue(WorkoutModel.objects.filter(strava_id=2).exists())
        self.assertFalse(WorkoutModel.objects.filter(strava_id=1).exists())


class MapHealthSportTypeTests(TestCase):
    """Apple HealthKit / Health Connect type names are mapped onto our
    sport types; unknown strings must fall back to 'Workout' (the
    frontend's label lookups crash on verbatim unknown types)."""

    def test_known_types_map(self):
        from .health import map_health_sport_type
        self.assertEqual(map_health_sport_type("running"), "Run")
        self.assertEqual(map_health_sport_type("BIKING"), "Ride")
        self.assertEqual(map_health_sport_type("swimming_open_water"), "Swim")
        self.assertEqual(map_health_sport_type("traditionalStrengthTraining"), "WeightTraining")
        self.assertEqual(map_health_sport_type("hiit"), "HighIntensityIntervalTraining")
        self.assertEqual(map_health_sport_type("cardio"), "HighIntensityIntervalTraining")
        self.assertEqual(map_health_sport_type("CARDIO"), "HighIntensityIntervalTraining")
        self.assertEqual(map_health_sport_type("RUNNING_TREADMILL"), "VirtualRun")
        self.assertEqual(map_health_sport_type("CYCLING_STATIONARY"), "VirtualRide")
        self.assertEqual(map_health_sport_type("boxing"), "Boxing")
        self.assertEqual(map_health_sport_type("MARTIAL_ARTS"), "MartialArts")
        self.assertEqual(map_health_sport_type("muayThai"), "MuayThai")
        self.assertEqual(map_health_sport_type("EXERCISE_TYPE_BASKETBALL"), "Basketball")

    def test_unknown_types_fall_back_to_workout(self):
        from .health import map_health_sport_type
        for unknown in ("underwater_hockey", "Quidditch", "", None, "not-a-real-sport"):
            with self.subTest(unknown=unknown):
                self.assertEqual(map_health_sport_type(unknown), "Workout")

    def test_already_ours_passes_through(self):
        from .health import map_health_sport_type
        self.assertEqual(map_health_sport_type("Pickleball"), "Pickleball")


class CrossSourceSportTypeConsistencyTests(TestCase):
    """The same physical activity must land on the SAME sport type no
    matter which provider imported it - the Legend Echoes and the goal
    sport groups match on that string. Garmin and Health share one
    normaliser (workouts.sport_types); Strava ships our vocabulary
    verbatim. This table is the contract between all three."""

    CASES = (
        # garmin typeKey, health type, strava sport_type, expected
        ("running", "RUNNING", "Run", "Run"),
        ("trail_running", "trailRunning", "TrailRun", "TrailRun"),
        ("treadmill_running", "TREADMILL", "VirtualRun", "VirtualRun"),
        ("cycling", "CYCLING", "Ride", "Ride"),
        ("indoor_cycling", "CYCLING_STATIONARY", "VirtualRide", "VirtualRide"),
        ("mountain_biking", "MOUNTAIN_BIKING", "MountainBikeRide", "MountainBikeRide"),
        ("e_bike", "E_BIKE", "EBikeRide", "EBikeRide"),
        ("walking", "WALKING", "Walk", "Walk"),
        ("hiking", "HIKING", "Hike", "Hike"),
        ("pool_swimming", "SWIMMING_POOL", "Swim", "Swim"),
        ("rowing", "ROWING", "Rowing", "Rowing"),
        ("indoor_rowing", "ROWING_MACHINE", "VirtualRow", "VirtualRow"),
        ("cardio", "CARDIO", "HighIntensityIntervalTraining", "HighIntensityIntervalTraining"),
        ("indoor_cardio", "INDOOR_CARDIO", "HighIntensityIntervalTraining", "HighIntensityIntervalTraining"),
        ("hiit", "HIGH_INTENSITY_INTERVAL_TRAINING", "HighIntensityIntervalTraining", "HighIntensityIntervalTraining"),
        ("strength_training", "TRADITIONAL_STRENGTH_TRAINING", "WeightTraining", "WeightTraining"),
        ("yoga", "YOGA", "Yoga", "Yoga"),
        ("elliptical", "ELLIPTICAL", "Elliptical", "Elliptical"),
        ("stair_stepper", "STAIR_CLIMBING_MACHINE", "StairStepper", "StairStepper"),
        ("cross_country_skiing", "SKIING_CROSS_COUNTRY", "NordicSki", "NordicSki"),
        ("soccer", "SOCCER", "Soccer", "Soccer"),
        ("boxing", "BOXING", "Boxing", "Boxing"),
    )

    def test_all_sources_agree(self):
        from .garmin import map_sport_type as garmin_map
        from .health import map_health_sport_type as health_map
        from .strava import _map_sport_type as strava_map
        for garmin_key, health_key, strava_key, expected in self.CASES:
            with self.subTest(expected=expected):
                self.assertEqual(
                    garmin_map({"activityType": {"typeKey": garmin_key}}), expected,
                    f"Garmin {garmin_key!r}",
                )
                self.assertEqual(health_map(health_key), expected, f"Health {health_key!r}")
                self.assertEqual(strava_map(strava_key), expected, f"Strava {strava_key!r}")


class HealthWorkoutMappingTests(TestCase):
    """OW workout payload -> Workout field values."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()
        self.user = CustomUser.objects.create_user(
            email="map@example.com", password="test-pw", first_name="Map", last_name="",
        )

    def _payload(self, **overrides):
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "running",
            "name": "Morning Run",
            "start_time": "2026-08-01T06:00:00Z",
            "end_time": "2026-08-01T06:30:00Z",
            "duration_seconds": 1800,
            "calories_kcal": 320.0,
            "distance_meters": 5000.0,
            "avg_heart_rate_bpm": 150,
            "source": {"name": "Health Connect"},
        }
        payload.update(overrides)
        return payload

    def test_full_mapping(self):
        from .health import workout_to_props
        props = workout_to_props(self.user, self._payload())
        self.assertEqual(props["health_id"], "9f1c2a34-0000-4aaa-bbbb-111122223333")
        self.assertEqual(props["sport_type"], "Run")
        self.assertEqual(props["duration"], datetime.timedelta(seconds=1800))
        self.assertEqual(props["distance"], 5.0)
        self.assertEqual(props["kcal"], 320)
        self.assertEqual(props["intensity_category"], 3)
        self.assertEqual(props["start_datetime"].isoformat(), "2026-08-01T06:00:00+00:00")

    def test_duration_derived_from_end_time(self):
        from .health import workout_to_props
        props = workout_to_props(self.user, self._payload(duration_seconds=None))
        self.assertEqual(props["duration"], datetime.timedelta(seconds=1800))

    def test_ow_unified_start_datetime_field(self):
        # Internal EventRecord uses start_datetime / end_datetime; the
        # public Workout schema aliases those as start_time / end_time.
        # Mapping only one spelling skipped the other payload shape.
        from .health import workout_to_props
        payload = self._payload()
        del payload["start_time"]
        del payload["end_time"]
        payload["start_datetime"] = "2026-08-01T06:00:00Z"
        payload["end_datetime"] = "2026-08-01T06:30:00Z"
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["duration"], datetime.timedelta(seconds=1800))
        self.assertEqual(props["start_datetime"].isoformat(), "2026-08-01T06:00:00+00:00")

    def test_android_sdk_camelcase_payload(self):
        # Health Connect SDK unified dump uses startDate/endDate and
        # duration inside values[], not duration_seconds.
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "RUNNING",
            "startDate": "2026-08-01T06:00:00Z",
            "endDate": "2026-08-01T06:30:00Z",
            "values": [{"type": "duration", "value": 1800, "unit": "s"}],
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["sport_type"], "Run")
        self.assertEqual(props["duration"], datetime.timedelta(seconds=1800))
        self.assertEqual(props["start_datetime"].isoformat(), "2026-08-01T06:00:00+00:00")

    def test_distance_from_values_array_metres(self):
        # Health Connect unified dump puts distance in values[] like duration,
        # not as a top-level distance_meters field.
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "CYCLING",
            "startDate": "2026-08-01T06:00:00Z",
            "endDate": "2026-08-01T07:00:00Z",
            "values": [
                {"type": "duration", "value": 3600, "unit": "s"},
                {"type": "distance", "value": 28000, "unit": "m"},
            ],
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["sport_type"], "Ride")
        self.assertEqual(props["distance"], 28.0)

    def test_distance_from_values_array_kilometres(self):
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "RUNNING",
            "startDate": "2026-08-01T06:00:00Z",
            "endDate": "2026-08-01T06:30:00Z",
            "values": [
                {"type": "duration", "value": 1800, "unit": "s"},
                {"type": "distance", "value": 5.0, "unit": "km"},
            ],
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["distance"], 5.0)

    def test_samsung_ski_uses_elevation_gain_and_descent_count(self):
        # Galaxy Watch / Samsung Health: vertical is altitudeGain, which
        # Open Wearables republishes as elevation_gain_meters. There is
        # no runs field; a small `count` on a ski session is the descents.
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "SKIING",
            "startDate": "2026-02-09T08:10:00Z",
            "endDate": "2026-02-09T11:40:00Z",
            "duration_seconds": 12600,
            "distance_meters": 28600,
            "calories_kcal": 980,
            "elevation_gain_meters": 1860.44,
            "count": 11,
            "source": {"provider": "samsung"},
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["sport_type"], "AlpineSki")
        self.assertEqual(props["elevation_m"], 1860.4)
        self.assertEqual(props["runs"], 11)
        self.assertEqual(props["distance"], 28.6)
        self.assertEqual(props["downhill_km"], 28.6)

    def test_samsung_altitude_gain_alias_and_values_array(self):
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "snowboarding",
            "startDate": "2026-02-09T08:10:00Z",
            "endDate": "2026-02-09T10:10:00Z",
            "values": [
                {"type": "altitude_gain", "value": 940, "unit": "m"},
            ],
            "countType": "DESCENT",
            "count": 6,
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["sport_type"], "Snowboard")
        self.assertEqual(props["elevation_m"], 940.0)
        self.assertEqual(props["runs"], 6)

    def test_samsung_does_not_invent_runs_or_vertical(self):
        # elev_high/elev_low is the altitude range, not metres skied.
        # A step-sized count, a single lap, and a non-ski count are not runs.
        from .health import workout_to_props
        ski = workout_to_props(self.user, self._payload(
            type="skiing",
            elev_high=3200,
            elev_low=1600,
            laps=[{"distanceM": 4000}],
            count=8000,
        ))
        self.assertNotIn("elevation_m", ski)
        self.assertNotIn("runs", ski)
        ride = workout_to_props(self.user, self._payload(
            type="cycling",
            elevation_gain_meters=640,
            count=12,
        ))
        self.assertEqual(ride["elevation_m"], 640.0)
        self.assertNotIn("runs", ride)

    def test_garmin_via_health_connect_keeps_gain_and_does_not_invent_runs(self):
        # Garmin's Health Connect export can include altitudeGain on the
        # session values. It does not include laps or a run count.
        from .health import workout_to_props
        with_gain = workout_to_props(self.user, {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "SKIING",
            "source": {"name": "Garmin Connect", "provider": "health_connect"},
            "startDate": "2026-02-09T08:10:00Z",
            "endDate": "2026-02-09T12:10:00Z",
            "values": [
                {"type": "duration", "value": 14400000, "unit": "ms"},
                {"type": "distance", "value": 28400, "unit": "m"},
                {"type": "calories", "value": 1100, "unit": "kcal"},
                {"type": "altitudeGain", "value": 1540, "unit": "m"},
            ],
        })
        self.assertEqual(with_gain["sport_type"], "AlpineSki")
        self.assertEqual(with_gain["elevation_m"], 1540.0)
        self.assertNotIn("runs", with_gain)
        self.assertEqual(with_gain["distance"], 28.4)

        bare = workout_to_props(self.user, {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223334",
            "type": "SKIING",
            "source": {"name": "Garmin Connect"},
            "startDate": "2026-02-09T08:10:00Z",
            "endDate": "2026-02-09T12:10:00Z",
            "values": [
                {"type": "duration", "value": 14400, "unit": "s"},
                {"type": "distance", "value": 28400, "unit": "m"},
                {"type": "calories", "value": 1100, "unit": "kcal"},
            ],
        })
        self.assertNotIn("elevation_m", bare)
        self.assertNotIn("runs", bare)
        self.assertEqual(bare["distance"], 28.4)

    def test_ski_descent_and_route_fill_vertical_when_ascent_is_missing(self):
        from .health import workout_to_props
        descent = workout_to_props(self.user, self._payload(
            type="skiing",
            distance_meters=0,
            values=[{"type": "altitudeLoss", "value": 2100, "unit": "m"}],
        ))
        self.assertEqual(descent["elevation_m"], 2100.0)
        route = workout_to_props(self.user, self._payload(
            type="skiing",
            distance_meters=0,
            route=[
                {"altitudeM": 1600},
                {"altitudeM": 2100},
                {"altitudeM": 1650},
                {"altitudeM": 2400},
            ],
        ))
        self.assertEqual(route["elevation_m"], 1250.0)
        # Ascent wins over the descent figure.
        both = workout_to_props(self.user, self._payload(
            type="skiing",
            elevation_gain_meters=900,
            altitudeLoss=2100,
        ))
        self.assertEqual(both["elevation_m"], 900.0)

    def test_ski_laps_count_as_runs_when_there_are_several(self):
        from .health import workout_to_props
        props = workout_to_props(self.user, self._payload(
            type="BACKCOUNTRY_SKIING",
            elevation_gain_meters=2100,
            segments=[
                {"kind": "lap", "distance_meters": 1200},
                {"kind": "lap", "distance_meters": 900},
                {"kind": "lap", "distance_meters": 1400},
            ],
        ))
        self.assertEqual(props["sport_type"], "BackcountrySki")
        self.assertEqual(props["runs"], 3)
        self.assertEqual(props["distance"], 5.0)
        self.assertEqual(props["downhill_km"], 3.5)

    def test_distance_from_health_connect_laps(self):
        # ExerciseSessionRecord often has no session distance; laps carry
        # distanceM in metres.
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "cycling",
            "startDate": "2026-08-01T06:00:00Z",
            "endDate": "2026-08-01T07:30:00Z",
            "values": [{"type": "duration", "value": 5400, "unit": "s"}],
            "laps": [
                {"distanceM": 12000},
                {"distanceM": 16000},
            ],
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["sport_type"], "Ride")
        self.assertEqual(props["distance"], 28.0)

    def test_duration_milliseconds_uses_start_end_span(self):
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "running",
            "startDate": "2026-08-01T06:00:00Z",
            "endDate": "2026-08-01T06:30:00Z",
            "values": [{"type": "duration", "value": 1_800_000, "unit": "ms"}],
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["duration"], datetime.timedelta(seconds=1800))

    def test_calories_from_values_array(self):
        from .health import workout_to_props
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "running",
            "startDate": "2026-08-01T06:00:00Z",
            "endDate": "2026-08-01T06:30:00Z",
            "values": [
                {"type": "duration", "value": 1800, "unit": "s"},
                {"type": "calories", "value": 412, "unit": "kcal"},
            ],
        }
        props = workout_to_props(self.user, payload)
        self.assertEqual(props["kcal"], 412)

    def test_exercise_type_prefix_maps_to_ride(self):
        from .health import map_health_sport_type
        self.assertEqual(map_health_sport_type("EXERCISE_TYPE_BIKING"), "Ride")
        self.assertEqual(map_health_sport_type("EXERCISE_TYPE_RUNNING"), "Run")

    def test_malformed_duration_does_not_abort_the_user_sync(self):
        from .health import _sync_user_workouts
        good = self._payload()
        bad = self._payload(id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", duration_seconds="PT30M")
        del bad["end_time"]
        with mock.patch("custom_user.health._fetch_workouts", return_value=[bad, good]):
            result = _sync_user_workouts(self.user)
        self.assertEqual(result["created"], 1)
        self.assertEqual(result["skipped"], 1)

    def test_missing_id_start_or_duration_returns_none(self):
        from .health import workout_to_props
        self.assertIsNone(workout_to_props(self.user, self._payload(id=None)))
        self.assertIsNone(workout_to_props(self.user, self._payload(start_time=None)))
        self.assertIsNone(workout_to_props(self.user, self._payload(duration_seconds=None, end_time=None)))

    def test_missing_distance_stays_none_not_zero(self):
        from .health import workout_to_props
        props = workout_to_props(self.user, self._payload(distance_meters=0))
        self.assertIsNone(props["distance"])
        props = workout_to_props(self.user, self._payload(distance_meters=None))
        self.assertIsNone(props["distance"])

    def test_distance_already_in_km_is_not_divided_again(self):
        from .health import workout_to_props
        # 5 km run in 25 min shipped as 5.0 under distance_meters.
        props = workout_to_props(self.user, self._payload(
            distance_meters=5.0, duration_seconds=1500,
        ))
        self.assertEqual(props["distance"], 5.0)

    def test_distance_derived_from_pace_when_metres_missing(self):
        from .health import workout_to_props
        props = workout_to_props(self.user, self._payload(
            distance_meters=0, duration_seconds=1500, avg_pace_sec_per_km=300,
        ))
        self.assertEqual(props["distance"], 5.0)

    def test_short_sprint_metres_stay_metres(self):
        from .health import workout_to_props
        props = workout_to_props(self.user, self._payload(
            distance_meters=50.0, duration_seconds=8,
        ))
        self.assertEqual(props["distance"], 0.05)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    DEBUG=True,
)
class HealthConnectorTests(TestCase):
    """The Open Wearables health connector: source resolution, sync
    dedup, and the link/unlink views."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()

        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            email="health@example.com", password="test-pw", first_name="Hea", last_name="",
        )
        # Linking Health requires a verified address (the 409 path adopts
        # an Open Wearables user by e-mail).
        self.user.is_verified = True
        self.user.save(update_fields=["is_verified"])
        self.start = timezone.now().replace(microsecond=0) - datetime.timedelta(hours=5)
        self.duration = datetime.timedelta(minutes=30)

    def _link_health(self):
        self.user.health_user_id = "11111111-2222-3333-4444-555555555555"
        self.user.save()

    def _ow_payload(self, **overrides):
        payload = {
            "id": "9f1c2a34-0000-4aaa-bbbb-111122223333",
            "type": "running",
            "start_time": self.start.isoformat().replace("+00:00", "Z"),
            "end_time": (self.start + self.duration).isoformat().replace("+00:00", "Z"),
            "duration_seconds": self.duration.total_seconds(),
            "calories_kcal": 300.0,
            "distance_meters": 4800.0,
            "avg_heart_rate_bpm": 140,
        }
        payload.update(overrides)
        return payload

    # ---- source resolution -------------------------------------------

    def test_only_health_linked(self):
        self._link_health()
        self.assertEqual(self.user.get_activity_source(), "health")

    def test_health_and_strava_without_choice_prefers_strava(self):
        self.user.strava_refresh_token = "gAAAAAencrypted"
        self._link_health()
        self.assertEqual(self.user.get_activity_source(), "strava")

    def test_health_explicit_choice_wins(self):
        self.user.garmin_tokens_enc = "gAAAAAencrypted"
        self._link_health()
        self.user.activity_source = "health"
        self.user.save()
        self.assertEqual(self.user.get_activity_source(), "health")

    def test_health_task_skips_when_other_source_selected(self):
        from .health import sync_health
        self.user.strava_refresh_token = "gAAAAAencrypted"
        self._link_health()
        result = sync_health(user__id=self.user.id)
        self.assertEqual(result.get("skipped"), "health is not the selected activity source")

    # ---- sync dedup ----------------------------------------------------

    def test_sync_creates_and_dedups_by_health_id(self):
        from .health import _sync_user_workouts
        self._link_health()
        with mock.patch("custom_user.health._fetch_workouts", return_value=[self._ow_payload()]):
            first = _sync_user_workouts(self.user)
            second = _sync_user_workouts(self.user)

        self.assertEqual(first["created"], 1)
        self.assertEqual(second["created"], 0)
        self.assertEqual(second["updated"], 1)
        self.assertEqual(Workout.objects.filter(health_id="9f1c2a34-0000-4aaa-bbbb-111122223333").count(), 1)

    def test_fetch_workouts_follows_nested_pagination_cursor(self):
        # Open Wearables returns PaginatedResponse: data[] + pagination.next_cursor.
        from .health import _fetch_workouts
        page1 = {
            "data": [self._ow_payload(id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")],
            "pagination": {"next_cursor": "cursor-2", "has_more": True},
        }
        page2 = {
            "data": [self._ow_payload(id="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")],
            "pagination": {"next_cursor": None, "has_more": False},
        }
        with mock.patch("custom_user.health._ow_request", side_effect=[page1, page2]) as req:
            workouts = _fetch_workouts("11111111-2222-3333-4444-555555555555", self.start)

        self.assertEqual(len(workouts), 2)
        self.assertEqual(req.call_count, 2)
        self.assertEqual(req.call_args_list[1].kwargs["params"]["cursor"], "cursor-2")
        self.assertEqual(req.call_args_list[0].kwargs["params"]["include"], "segments")

    def test_empty_data_page_does_not_fall_through_to_items(self):
        from .health import _ow_page_items_and_cursor
        items, cursor = _ow_page_items_and_cursor({
            "data": [],
            "items": [{"id": "should-not-be-used"}],
            "pagination": {"has_more": False},
        })
        self.assertEqual(items, [])
        self.assertIsNone(cursor)

    def test_wait_for_ingest_retries_empty_fetch(self):
        from .health import _sync_user_workouts
        self._link_health()
        payload = self._ow_payload()
        with mock.patch("time.sleep") as slept, \
                mock.patch("custom_user.health._fetch_workouts", side_effect=[[], [payload]]) as fetch:
            result = _sync_user_workouts(self.user, wait_for_ingest=True)
        self.assertEqual(result["created"], 1)
        self.assertEqual(fetch.call_count, 2)
        slept.assert_called()

    def test_sync_skips_cross_provider_duplicate(self):
        from .health import _sync_user_workouts
        Workout.objects.create(
            user=self.user, sport_type="Run", start_datetime=self.start,
            duration=self.duration, intensity_category=2, strava_id=112233,
        )
        self._link_health()
        with mock.patch("custom_user.health._fetch_workouts", return_value=[self._ow_payload()]):
            result = _sync_user_workouts(self.user)

        self.assertEqual(result["created"], 0)
        self.assertEqual(Workout.objects.filter(user=self.user).count(), 1)
        existing = Workout.objects.get(strava_id=112233)
        # Missing kilometres on the Strava copy are filled from Health
        # Connect rather than leaving a km challenge at 0.
        self.assertEqual(result["updated"], 1)
        self.assertEqual(float(existing.distance), 4.8)

    def test_sync_fills_distance_on_manual_duplicate(self):
        # A hand-logged ride of the same session must pick up Health
        # Connect kilometres instead of staying blank (km challenges).
        from .health import _sync_user_workouts
        manual = Workout.objects.create(
            user=self.user, sport_type="Ride", start_datetime=self.start,
            duration=self.duration, intensity_category=2, distance=0,
        )
        self._link_health()
        with mock.patch("custom_user.health._fetch_workouts", return_value=[self._ow_payload(type="cycling")]):
            result = _sync_user_workouts(self.user)
        manual.refresh_from_db()
        self.assertEqual(result["created"], 0)
        self.assertEqual(result["updated"], 1)
        self.assertEqual(float(manual.distance), 4.8)
        self.assertEqual(manual.health_id, "9f1c2a34-0000-4aaa-bbbb-111122223333")

    # ---- link / unlink views -------------------------------------------

    def test_link_view_unconfigured_returns_503(self):
        from .health import HealthConfigError
        self.client.force_authenticate(self.user)
        with mock.patch("custom_user.health.generate_invitation", side_effect=HealthConfigError):
            response = self.client.post("/api/health/link/", {}, format="json")
        self.assertEqual(response.status_code, 503)

    def test_link_view_returns_invitation_and_sets_source(self):
        # The mocked generate_invitation stands in for the real one,
        # which also creates the OW user and stores health_user_id.
        self.user.health_user_id = "11111111-2222-3333-4444-555555555555"
        self.user.save()
        self.client.force_authenticate(self.user)
        invitation = {"code": "ABC-DEF", "host": "https://health.example.com", "expires_at": "2026-08-05T00:00:00Z"}
        with mock.patch("custom_user.health.generate_invitation", return_value=invitation), \
                mock.patch("custom_user.health.sync_health") as sync_task:
            response = self.client.post("/api/health/link/", {}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["code"], "ABC-DEF")
        self.user.refresh_from_db()
        self.assertEqual(self.user.activity_source, "health")
        # Health is the only linked provider -> initial import is queued.
        sync_task.delay.assert_called_once()

    def test_link_view_no_initial_import_when_other_source_active(self):
        self.user.strava_refresh_token = "gAAAAAencrypted"
        self.user.activity_source = "strava"
        self.user.save()
        self.client.force_authenticate(self.user)
        invitation = {"code": "ABC-DEF", "host": "https://health.example.com", "expires_at": None}
        with mock.patch("custom_user.health.generate_invitation", return_value=invitation), \
                mock.patch("custom_user.health.sync_health") as sync_task:
            response = self.client.post("/api/health/link/", {}, format="json")

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        # Strava stays the source; linking a second provider never flips it.
        self.assertEqual(self.user.activity_source, "strava")
        sync_task.delay.assert_not_called()

    def test_unlink_clears_fields_and_stale_source(self):
        self._link_health()
        self.user.activity_source = "health"
        self.user.health_last_synced_at = timezone.now()
        self.user.save()
        self.client.force_authenticate(self.user)

        response = self.client.post("/api/health/unlink/")
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.health_user_id)
        self.assertIsNone(self.user.health_last_synced_at)
        self.assertIsNone(self.user.activity_source)

    def test_sync_view_blocked_when_other_source_selected(self):
        self.user.strava_refresh_token = "gAAAAAencrypted"
        self._link_health()
        self.user.activity_source = "strava"
        self.user.save()
        self.client.force_authenticate(self.user)

        response = self.client.get("/api/health/sync/")
        self.assertEqual(response.status_code, 400)

    def test_sync_view_cooldown_is_two_minutes_not_sixty(self):
        self._link_health()
        self.user.health_last_synced_at = timezone.now() - datetime.timedelta(minutes=3)
        self.user.save()
        self.client.force_authenticate(self.user)
        empty = {"fetched": 0, "created": 0, "updated": 0, "skipped": 0, "duplicates_skipped": 0}
        with mock.patch("custom_user.health._sync_user_workouts", return_value=empty):
            response = self.client.get("/api/health/sync/")
        self.assertEqual(response.status_code, 200)

    def test_sync_view_blocked_within_two_minutes(self):
        self._link_health()
        self.user.health_last_synced_at = timezone.now() - datetime.timedelta(seconds=30)
        self.user.save()
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/health/sync/")
        self.assertEqual(response.status_code, 429)


class HealthBeatTaskTests(TestCase):
    """Hourly Health import only fires if DatabaseScheduler has the row
    AND the worker has the task registered (autodiscover loads tasks.py)."""

    def test_periodic_task_seeded_and_enabled(self):
        from django_celery_beat.models import PeriodicTask
        task = PeriodicTask.objects.get(name="health_sync")
        self.assertEqual(task.task, "custom_user.health.daily_health_sync")
        self.assertTrue(task.enabled)

    def test_worker_autodiscover_registers_daily_health_sync(self):
        from workout_challenge.celery import app
        import custom_user.tasks  # noqa: F401 - what autodiscover imports
        self.assertIn("custom_user.health.daily_health_sync", app.tasks)
        self.assertIn("custom_user.health.sync_health", app.tasks)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class HealthOwAuthTests(TestCase):
    """Developer-JWT auth against Open Wearables: login caching, 401
    relogin retry, and adopting an existing OW user on 409."""

    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()
        self.user = CustomUser.objects.create_user(
            email="owauth@example.com", password="test-pw", first_name="Owa", last_name="",
        )
        self.cfg = {
            "base_url": "https://ow.example.com",
            "developer_email": "admin@example.com",
            "developer_password": "secret",
            "enabled": True,
        }

    def _login_response(self, token="jwt-1"):
        resp = mock.Mock()
        resp.status_code = 200
        resp.json.return_value = {"access_token": token, "expires_in": 3600}
        return resp

    def test_developer_token_is_cached(self):
        from .health import _developer_token
        with mock.patch("custom_user.health.requests.post", return_value=self._login_response()) as mock_post:
            self.assertEqual(_developer_token(self.cfg), "jwt-1")
            self.assertEqual(_developer_token(self.cfg), "jwt-1")  # cache hit
        self.assertEqual(mock_post.call_count, 1)

    def test_request_relogs_in_once_on_401(self):
        from .health import _ow_request
        login = self._login_response()
        unauthorized = mock.Mock(status_code=401)
        ok = mock.Mock()
        ok.status_code = 200
        ok.json.return_value = {"ok": True}
        with mock.patch("site_settings.models.resolve_health_settings", return_value=self.cfg), \
                mock.patch("custom_user.health.requests.post", return_value=login) as mock_post, \
                mock.patch("custom_user.health.requests.request", side_effect=[unauthorized, ok]) as mock_req:
            # First call uses a stale cached token -> 401 -> fresh login -> retry.
            from django.core.cache import cache
            cache.set(f"health_developer_jwt_{self.cfg['base_url']}_{self.cfg['developer_email']}", "stale", 3600)
            result = _ow_request("GET", "/users")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(mock_req.call_count, 2)
        self.assertEqual(mock_post.call_count, 1)

    def test_ensure_user_adopts_existing_on_409(self):
        from .health import ensure_health_user
        adopted = {"data": [{"id": "aaaa-bbbb"}]}
        with mock.patch("custom_user.health._ow_request", side_effect=[{"_conflict": True}, adopted]) as mock_req:
            health_user_id = ensure_health_user(self.user)
        self.assertEqual(health_user_id, "aaaa-bbbb")
        self.user.refresh_from_db()
        self.assertEqual(self.user.health_user_id, "aaaa-bbbb")
        # POST /users then GET /users?email=...
        self.assertEqual(mock_req.call_args_list[0].args[:2], ("POST", "/users"))
        self.assertEqual(mock_req.call_args_list[1].args[:2], ("GET", "/users"))


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    MAIN_HOST="https://workout.example.com",
)
class PasswordResetFlowTests(TestCase):
    """The login-page password reset: request endpoint must answer
    identically for known and unknown addresses (no user enumeration by
    status, body or timing) and queue the email via Celery; the confirm
    endpoint validates uid+token+password, blacklists outstanding
    refresh tokens, and a used token dies with the password change."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            email="resetme@example.com",
            password="Old-Pass-123!",
            first_name="Rita",
            last_name="",
        )

    def _request_reset(self, email):
        with mock.patch("custom_user.emails.celery_emails.password_reset_email.apply_async") as queued:
            response = self.client.post("/api/password-reset/request/", {"email": email}, format="json")
        return response, queued

    def _uid_token(self):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode

        return urlsafe_base64_encode(force_bytes(self.user.pk)), default_token_generator.make_token(self.user)

    def test_known_email_queues_the_reset_email(self):
        response, queued = self._request_reset("resetme@example.com")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["detail"], "Password reset e-mail sent.")
        queued.assert_called_once()
        user_pk, reset_url = queued.call_args.kwargs["args"]
        self.assertEqual(user_pk, self.user.pk)
        self.assertRegex(reset_url, r"^https://workout\.example\.com/password/reset/[^/]+/[^/]+/$")

    def test_unknown_email_answers_identically_and_queues_nothing(self):
        response, queued = self._request_reset("nobody@example.com")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["detail"], "Password reset e-mail sent.")
        queued.assert_not_called()

    def test_email_lookup_is_case_insensitive(self):
        # normalize_email() only lowercases the domain - a mixed-case
        # local part must still find the account.
        response, queued = self._request_reset("ResetMe@example.com")
        self.assertEqual(response.status_code, 200)
        queued.assert_called_once()

    def test_confirm_with_bad_token_fails_with_uniform_message(self):
        uid, _token = self._uid_token()
        response = self.client.post(
            "/api/password-reset/confirm/",
            {"uid": uid, "token": "bogus-token", "new_password": "New-Pass-456!"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["non_field_errors"][0]), "This reset link is invalid or has expired.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Old-Pass-123!"))

    def test_confirm_with_bad_uid_gives_the_same_message(self):
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode

        uid = urlsafe_base64_encode(force_bytes(999999))
        response = self.client.post(
            "/api/password-reset/confirm/",
            {"uid": uid, "token": "x-y", "new_password": "New-Pass-456!"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(str(response.data["non_field_errors"][0]), "This reset link is invalid or has expired.")

    def test_confirm_rejects_weak_password(self):
        uid, token = self._uid_token()
        response = self.client.post(
            "/api/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "123"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Old-Pass-123!"))

    def test_confirm_sets_password_and_kills_sessions(self):
        # An outstanding refresh token stands in for a logged-in session.
        from rest_framework_simplejwt.tokens import RefreshToken

        RefreshToken.for_user(self.user)
        uid, token = self._uid_token()
        response = self.client.post(
            "/api/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "New-Pass-456!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-Pass-456!"))

        # The reset token died with the password change (no reuse) ...
        reuse = self.client.post(
            "/api/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "Other-Pass-789!"},
            format="json",
        )
        self.assertEqual(reuse.status_code, 400)

        # ... and the pre-reset refresh token is blacklisted.
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

        outstanding = OutstandingToken.objects.filter(user=self.user)
        self.assertTrue(outstanding.exists())
        for tok in outstanding:
            self.assertTrue(BlacklistedToken.objects.filter(token=tok).exists())


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class PasswordChangeRequiresCurrentTests(TestCase):
    """PATCH /api/user/me/ must not change the password without the current one."""

    def setUp(self):
        cache.clear()
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            email="chg@example.com", password="Old-Pass-123!", first_name="Cee", last_name="",
        )
        self.client.force_authenticate(self.user)

    def test_rejects_password_change_without_current(self):
        response = self.client.patch(
            "/api/user/me/", {"password": "New-Pass-456!"}, format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Old-Pass-123!"))

    def test_rejects_wrong_current_password(self):
        response = self.client.patch(
            "/api/user/me/",
            {"password": "New-Pass-456!", "current_password": "nope"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Old-Pass-123!"))

    def test_accepts_password_change_with_current(self):
        response = self.client.patch(
            "/api/user/me/",
            {"password": "New-Pass-456!", "current_password": "Old-Pass-123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-Pass-456!"))

    def test_rejects_email_change_without_current(self):
        response = self.client.patch(
            "/api/user/me/",
            {"email": "new@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "chg@example.com")


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    MAIN_HOST="https://workout.example.com",
    EMAIL_FROM="workout@example.com",
    EMAIL_REPLY_TO=["support@example.com"],
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class PasswordResetEmailTests(TestCase):
    """The queued celery task renders and sends the reset email; the
    reply-to footer must be a single address, not the raw list."""

    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create_user(
            email="resetme@example.com",
            password="Old-Pass-123!",
            first_name="Rita",
            last_name="",
        )

    def test_task_sends_email_with_reset_link_and_scalar_reply_to(self):
        from django.core import mail

        from .emails.celery_emails import password_reset_email

        reset_url = "https://workout.example.com/password/reset/MQ/some-token/"
        result = password_reset_email(self.user.pk, reset_url)
        self.assertIn("queued", result)
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ["resetme@example.com"])
        body = email.alternatives[0][0]
        self.assertIn(reset_url, body)
        self.assertIn("mailto:support@example.com", body)
        self.assertNotIn("['", body)  # no raw Python list in the footer

    def test_task_ignores_deleted_user(self):
        from .emails.celery_emails import password_reset_email

        self.assertIn("not found", password_reset_email(999999, "https://x/"))

    def test_reset_template_uses_volt_brand_and_fork_repo(self):
        from django.core import mail
        from .emails.celery_emails import password_reset_email

        password_reset_email(self.user.pk, "https://workout.example.com/password/reset/MQ/tok/")
        body = mail.outbox[-1].alternatives[0][0]
        self.assertIn("#d7ff3e", body)
        self.assertIn("#0b0b0c", body)
        self.assertIn("github.com/bandulix/workout_challenge", body)
        self.assertNotIn("#075985", body)
        self.assertNotIn("vanalmsick", body)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    MAIN_HOST="https://workout.example.com",
    EMAIL_FROM="workout@example.com",
    EMAIL_REPLY_TO=["support@example.com"],
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    REGISTRATION_TOKEN="test-invite-token",
)
class EmailVerifyFlowTests(TestCase):
    """Signup mails a confirm link, not the welcome. Welcome and weekly
    mail wait until the address is confirmed. Resend is own-inbox only."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()

    def _user(self, email="new@example.com", verified=False):
        user = CustomUser.objects.create_user(
            email=email, password="Sup3r-Secret!Pass", first_name="Ned", last_name="",
        )
        if verified:
            user.is_verified = True
            user.save(update_fields=["is_verified"])
        return user

    def _uid_token(self, user):
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        from .emails.tokens import email_verify_token
        return urlsafe_base64_encode(force_bytes(user.pk)), email_verify_token.make_token(user)

    def test_signup_queues_verify_not_welcome(self):
        with mock.patch("custom_user.models.verify_email.apply_async") as queued_verify, \
             mock.patch("custom_user.emails.celery_emails.welcome_email.apply_async") as queued_welcome:
            response = self.client.post("/api/user/", {
                "email": "fresh@example.com",
                "first_name": "Fay",
                "last_name": "",
                "password": "Sup3r-Secret!Pass",
                "invite_token": "test-invite-token",
            }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        queued_verify.assert_called()
        queued_welcome.assert_not_called()
        user = CustomUser.objects.get(email="fresh@example.com")
        self.assertFalse(user.is_verified)

    def test_confirm_marks_verified_and_queues_welcome_once(self):
        user = self._user()
        uid, token = self._uid_token(user)
        with mock.patch("custom_user.emails.celery_emails.welcome_email.apply_async") as queued:
            first = self.client.post("/api/email-verify/confirm/", {"uid": uid, "token": token}, format="json")
            second = self.client.post("/api/email-verify/confirm/", {"uid": uid, "token": token}, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_verified)
        queued.assert_called_once()

    def test_confirm_rejects_bad_token_with_uniform_message(self):
        user = self._user()
        uid, _token = self._uid_token(user)
        response = self.client.post(
            "/api/email-verify/confirm/",
            {"uid": uid, "token": "bogus"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("invalid or has expired", str(response.data))
        user.refresh_from_db()
        self.assertFalse(user.is_verified)

    def test_welcome_skips_unverified(self):
        from django.core import mail
        from .emails.celery_emails import welcome_email
        user = self._user()
        result = welcome_email(user.pk)
        self.assertIn("skip unverified", result)
        self.assertEqual(len(mail.outbox), 0)

    def test_welcome_sends_after_confirm_with_brand(self):
        from django.core import mail
        from .emails.celery_emails import welcome_email
        user = self._user(verified=True)
        result = welcome_email(user.pk)
        self.assertEqual(result["email"], user.email)
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].alternatives[0][0]
        self.assertIn("#d7ff3e", body)
        self.assertIn("github.com/bandulix/workout_challenge", body)
        self.assertIn("Drill Instructor", body)
        self.assertNotIn("#075985", body)

    def test_verify_task_sends_link(self):
        from django.core import mail
        from .emails.celery_emails import verify_email
        user = self._user()
        verify_email(user.pk)
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].alternatives[0][0]
        self.assertIn("/email/verify/", body)
        self.assertIn("Confirm", body)
        self.assertIn("#d7ff3e", body)

    def test_weekly_skips_unverified(self):
        from django.core import mail
        from .emails.celery_emails import weekly_email
        user = self._user()
        user.email_mid_week = True
        user.save(update_fields=["email_mid_week"])
        result = weekly_email(user.pk)
        self.assertIn("skip unverified", result)
        self.assertEqual(len(mail.outbox), 0)

    def test_resend_requires_login_and_cools_down(self):
        user = self._user()
        denied = self.client.post("/api/email-verify/resend/")
        self.assertEqual(denied.status_code, 401)
        self.client.force_authenticate(user)
        with mock.patch("custom_user.emails.celery_emails.verify_email.apply_async") as queued:
            first = self.client.post("/api/email-verify/resend/")
            second = self.client.post("/api/email-verify/resend/")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)
        queued.assert_called_once()

    def test_changing_email_unsets_verified(self):
        user = self._user(verified=True)
        self.client.force_authenticate(user)
        with mock.patch("custom_user.models.verify_email.apply_async") as queued:
            response = self.client.patch(
                f"/api/user/{user.pk}/",
                {"email": "moved@example.com", "current_password": "Sup3r-Secret!Pass"},
                format="json",
            )
        self.assertEqual(response.status_code, 200, response.content)
        user.refresh_from_db()
        self.assertEqual(user.email, "moved@example.com")
        self.assertFalse(user.is_verified)
        queued.assert_called()


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    REGISTRATION_TOKEN="",
)
class SignupPrivacyAndAdminTests(TestCase):
    def setUp(self):
        for target in (
            "competition.scorer.trigger_recalc_points",
            "custom_user.models.verify_email.apply_async",
        ):
            patcher = mock.patch(target)
            self.addCleanup(patcher.stop)
            patcher.start()
        self.client = APIClient()

    def test_duplicate_email_does_not_name_the_field(self):
        CustomUser.objects.create_user(
            email="taken@example.com", password="test-pw", first_name="Ann", last_name="",
        )
        response = self.client.post("/api/user/", {
            "email": "Taken@example.com",
            "first_name": "Bob",
            "last_name": "",
            "password": "Sup3r-Secret!Pass",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertNotIn("already exists", json.dumps(body).lower())
        self.assertIn("email", body)

    def test_usernames_are_deduped(self):
        a = CustomUser.objects.create_user(
            email="one@example.com", password="test-pw", first_name="Alex", last_name="",
        )
        b = CustomUser.objects.create_user(
            email="two@example.com", password="test-pw", first_name="Alex", last_name="",
        )
        self.assertEqual(a.username, "Alex")
        self.assertEqual(b.username, "Alex 2")

    @override_settings(REGISTRATION_TOKEN="secret-invite")
    def test_closed_registration_does_not_auto_promote(self):
        user = CustomUser.objects.create_user(
            email="first@example.com", password="test-pw", first_name="Fay", last_name="",
        )
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_clear_competitions_cleans_points_without_crashing(self):
        """m2m clear() sends pk_set=None - it used to crash AFTER the
        relation was cleared, leaving the user's points rows behind."""
        from competition.models import Competition, Points
        from workouts.models import Workout
        import datetime as dt
        from django.utils import timezone

        user = CustomUser.objects.create_user(
            email="clear@example.com", password="test-pw", first_name="Cleo", last_name="",
        )
        today = timezone.localdate()
        cup = Competition.objects.create(
            owner=user, name="Clear Cup",
            start_date=today - dt.timedelta(days=1), end_date=today + dt.timedelta(days=7),
        )
        user.my_competitions.add(cup)
        Workout.objects.create(
            user=user, sport_type="Run", start_datetime=timezone.now().replace(microsecond=0),
            duration=dt.timedelta(minutes=30), intensity_category=2,
        )
        self.assertTrue(Points.objects.filter(workout__user=user).exists())

        user.my_competitions.clear()  # must not raise (and must clean up)

        self.assertFalse(Points.objects.filter(workout__user=user, goal__competition=cup).exists())


class ClientIpThrottleTests(TestCase):
    def test_loopback_uses_x_real_ip(self):
        from custom_user.throttles import client_ip
        req = mock.Mock()
        req.META = {"REMOTE_ADDR": "127.0.0.1", "HTTP_X_REAL_IP": "203.0.113.9"}
        self.assertEqual(client_ip(req), "203.0.113.9")

    def test_direct_client_ignores_xff(self):
        from custom_user.throttles import client_ip
        req = mock.Mock()
        req.META = {
            "REMOTE_ADDR": "203.0.113.9",
            "HTTP_X_FORWARDED_FOR": "198.51.100.1",
        }
        self.assertEqual(client_ip(req), "203.0.113.9")


class TokenCryptoTests(TestCase):
    def test_corrupt_fernet_does_not_fail_open(self):
        from custom_user.token_crypto import decrypt_token
        self.assertEqual(decrypt_token("gAAAA-not-a-real-token"), "")
        self.assertEqual(decrypt_token("legacy-plaintext-token"), "legacy-plaintext-token")


class GarminDistanceMappingTests(TestCase):
    """Garmin list payloads are metres; bike exports sometimes nest the
    figure or (rarely) already ship kilometres — keep both honest."""

    def test_metres_become_kilometres(self):
        from .garmin import activity_to_workout_props, distance_km_from_garmin
        activity = {
            "activityId": 1,
            "activityType": {"typeKey": "cycling"},
            "startTimeGMT": "2026-10-01T10:00:00.000Z",
            "duration": 3600,
            "distance": 28000,
        }
        user = CustomUser.objects.create_user(
            email="bike@example.com", password="test-pw", first_name="B",
        )
        props = activity_to_workout_props(user, activity)
        self.assertEqual(props["distance"], 28.0)
        self.assertEqual(props["sport_type"], "Ride")
        self.assertEqual(distance_km_from_garmin(activity, 3600), 28.0)

    def test_summary_dto_distance_and_elapsed_fallback(self):
        from .garmin import activity_to_workout_props
        activity = {
            "activityId": 2,
            "activityType": {"typeKey": "biking_road"},
            "startTimeGMT": "2026-10-02T10:00:00.000Z",
            "elapsedDuration": 5400,
            "summaryDTO": {"distance": 42000},
        }
        user = CustomUser.objects.create_user(
            email="bike2@example.com", password="test-pw", first_name="B2",
        )
        props = activity_to_workout_props(user, activity)
        self.assertIsNotNone(props)
        self.assertEqual(props["distance"], 42.0)
        self.assertEqual(props["duration"].total_seconds(), 5400)

    def test_small_kilometre_value_not_divided_again(self):
        from .garmin import distance_km_from_garmin
        activity = {
            "activityType": {"typeKey": "cycling"},
            "distance": 28.0,
        }
        # 28 km in 70 minutes → athletic cycling pace band.
        self.assertEqual(distance_km_from_garmin(activity, 70 * 60), 28.0)

