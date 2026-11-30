"""
URL configuration for workout_challenge project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from custom_user.jwt_views import (
    CookieTokenObtainPairView,
    CookieTokenRefreshView,
    CookieTokenLogoutView,
)
from rest_framework.routers import DefaultRouter
from competition.views import CompetitionViewSet, TeamViewSet, ActivityGoalViewSet, PointsViewSet, CompetitionStatsQueryView, CompetitionStatsSummaryView, FeedQueryView, JoinCompetitionView, JoinTeamView, CeleryQueryView, PointsFactorsView
from competition.duel_api import (
    DuelBlockView,
    DuelCreateView,
    DuelDetailView,
    DuelForfeitView,
    DuelMineView,
    DuelPingView,
    DuelRematchView,
    DuelRespondView,
)
from competition.expedition_api import ExpeditionShortcutVoteView, ExpeditionView
from competition.hall import HallArchiveView, HallPhotoFileView, HallPhotoListView
from competition.skiweek_api import (
    SkiWeekCardImageView,
    SkiWeekCardView,
    SkiWeekMeterView,
    SkiWeekResortListView,
    SkiWeekSipPhotoView,
    SkiWeekSipView,
    SkiWeekView,
    SkiWeekWeatherView,
    SkiWeekYellowAckView,
    SkiWeekYellowCardView,
)
from workouts.views import WorkoutViewSet
from custom_user.views import CustomUserViewSet, LinkStravaView, UnlinkStravaView, ResetStravaView, SyncStravaView, StravaStateView, PasswordResetView, PasswordResetConfirmView, EmailVerifyConfirmView, EmailVerifyResendView, LinkGarminView, LinkGarminMfaView, UnlinkGarminView, SyncGarminView, LinkHealthView, UnlinkHealthView, SyncHealthView
from custom_user.link_https import reject_insecure_link


def _https_required(view_cls):
    """Wrap a CBV so Garmin/Strava link flows refuse cleartext HTTP (except DEBUG)."""
    class Wrapped(view_cls):
        def dispatch(self, request, *args, **kwargs):
            blocked = reject_insecure_link(request)
            if blocked is not None:
                return blocked
            return super().dispatch(request, *args, **kwargs)
    Wrapped.__name__ = view_cls.__name__
    Wrapped.__qualname__ = view_cls.__qualname__
    Wrapped.__module__ = view_cls.__module__
    return Wrapped


SecureStravaStateView = _https_required(StravaStateView)
SecureLinkStravaView = _https_required(LinkStravaView)
SecureLinkGarminView = _https_required(LinkGarminView)
SecureLinkHealthView = _https_required(LinkHealthView)


# Token endpoints: httpOnly refresh cookie + throttled obtain/refresh.
# Aliases keep workout_challenge.tests.TokenThrottleSplitTests importing
# the historical Throttled* names.
ThrottledTokenObtainPairView = CookieTokenObtainPairView
ThrottledTokenRefreshView = CookieTokenRefreshView
from drill_instructor.comeback import (
    ComebackBenchView,
    ComebackSupportOfferCreateView,
    ComebackSupportOfferRespondView,
)
from drill_instructor.views import (
    DrillInstructorPersonaViewSet,
    DrillInstructorConfigViewSet,
    DrillInstructorMessageViewSet,
    DrillInstructorTestMessageView,
    LegendEchoViewSet,
)
from site_settings.views import SiteSettingsView
from push_notifications.views import (
    PushSubscribeView,
    PushUnsubscribeView,
    PushStatusView,
    PushTestView,
)
from readiness.views import (
    ChallengeReadinessSettingView,
    ReadinessCheckInView,
    ReadinessDataView,
    ReadinessNoticeAckView,
    ReadinessPreferenceView,
    ReadinessTodayView,
)
from .views import ApkVersionView, ReleaseVersionView

router = DefaultRouter()
router.register(r'competition', CompetitionViewSet, basename='competition')
router.register(r'team', TeamViewSet, basename='teams')
router.register(r'goal', ActivityGoalViewSet, basename='goal')
router.register(r'workout', WorkoutViewSet, basename='workout')
router.register(r'point', PointsViewSet, basename='points')
router.register(r'user', CustomUserViewSet, basename='cutomuser')
router.register(r'drill-instructor/persona', DrillInstructorPersonaViewSet, basename='drill-persona')
router.register(r'drill-instructor/config', DrillInstructorConfigViewSet, basename='drill-config')
router.register(r'drill-instructor/message', DrillInstructorMessageViewSet, basename='drill-message')
router.register(r'drill-instructor/echoes', LegendEchoViewSet, basename='drill-echo')

urlpatterns = [
    path('api/', include([
        path('', include(router.urls)),
        path('competition/<int:competition_id>/duels/', DuelCreateView.as_view(), name='competition-duels'),
        path('duels/', DuelMineView.as_view(), name='duels-mine'),
        path('duels/block/', DuelBlockView.as_view(), name='duels-block'),
        path('duels/pings/', DuelPingView.as_view(), name='duels-pings'),
        path('duels/<int:duel_id>/', DuelDetailView.as_view(), name='duels-detail'),
        path('duels/<int:duel_id>/respond/', DuelRespondView.as_view(), name='duels-respond'),
        path('duels/<int:duel_id>/forfeit/', DuelForfeitView.as_view(), name='duels-forfeit'),
        path('duels/<int:duel_id>/rematch/', DuelRematchView.as_view(), name='duels-rematch'),
        path('competition/<int:competition_id>/expedition/', ExpeditionView.as_view(), name='competition-expedition'),
        path('skiweek/resorts/', SkiWeekResortListView.as_view(), name='skiweek-resorts'),
        path('hall/archive/', HallArchiveView.as_view(), name='hall-archive'),
        path('hall/photos/', HallPhotoListView.as_view(), name='hall-photos'),
        path('hall/photos/<str:kind>/<int:pk>/', HallPhotoFileView.as_view(), name='hall-photo'),
        path('competition/<int:competition_id>/skiweek/', SkiWeekView.as_view(), name='competition-skiweek'),
        path('competition/<int:competition_id>/skiweek/weather/', SkiWeekWeatherView.as_view(), name='competition-skiweek-weather'),
        path('competition/<int:competition_id>/skiweek/sips/', SkiWeekSipView.as_view(), name='competition-skiweek-sips'),
        path('competition/<int:competition_id>/skiweek/meter/', SkiWeekMeterView.as_view(), name='competition-skiweek-meter'),
        path('competition/<int:competition_id>/skiweek/cards/', SkiWeekCardView.as_view(), name='competition-skiweek-cards'),
        path('competition/<int:competition_id>/skiweek/cards/<int:card_id>/image/', SkiWeekCardImageView.as_view(), name='competition-skiweek-card-image'),
        path('competition/<int:competition_id>/skiweek/sips/<int:entry_id>/photo/', SkiWeekSipPhotoView.as_view(), name='competition-skiweek-sip-photo'),
        path('competition/<int:competition_id>/skiweek/sips/<int:entry_id>/yellow/', SkiWeekYellowCardView.as_view(), name='competition-skiweek-yellow'),
        path('competition/<int:competition_id>/skiweek/yellow/<int:card_id>/ack/', SkiWeekYellowAckView.as_view(), name='competition-skiweek-yellow-ack'),
        path('competition/<int:competition_id>/expedition/shortcut-vote/', ExpeditionShortcutVoteView.as_view(), name='competition-expedition-shortcut-vote'),
        path('drill-instructor/comeback/', ComebackBenchView.as_view(), name='comeback-bench'),
        path('drill-instructor/comeback/offers/', ComebackSupportOfferCreateView.as_view(), name='comeback-support-offers'),
        path('drill-instructor/comeback/offers/<int:offer_id>/respond/', ComebackSupportOfferRespondView.as_view(), name='comeback-support-offer-respond'),
        path('stats/<int:competition>/', CompetitionStatsQueryView.as_view(), name='competition-stats'),
        path('stats/<int:competition>/summary/', CompetitionStatsSummaryView.as_view(), name='competition-stats-summary'),
        path('feed/<int:competition>/', FeedQueryView.as_view(), name='competition-feed'),
        path('join/competition/<str:join_code>/', JoinCompetitionView.as_view(), name='join-competition'),
        path('join/team/', JoinTeamView.as_view(), name='join-team'),
        path('strava/state/', SecureStravaStateView.as_view(), name='strava-state'),
        path('strava/link/<str:code>/<path:state>/', SecureLinkStravaView.as_view(), name='strava-link'),
        # Missing state must still hit the view (JSON 400) instead of
        # falling through to a bare 404 HTML page the frontend can't parse.
        path('strava/link/<str:code>/', SecureLinkStravaView.as_view(), name='strava-link-no-state'),
        path('strava/unlink/', UnlinkStravaView.as_view(), name='strava-unlink'),
        path('strava/reset/', ResetStravaView.as_view(), name='strava-reset'),
        path('strava/sync/', SyncStravaView.as_view(), name='strava-sync'),
        path('garmin/link/', SecureLinkGarminView.as_view(), name='garmin-link'),
        path('garmin/link/mfa/', _https_required(LinkGarminMfaView).as_view(), name='garmin-link-mfa'),
        path('garmin/unlink/', UnlinkGarminView.as_view(), name='garmin-unlink'),
        path('garmin/sync/', SyncGarminView.as_view(), name='garmin-sync'),
        path('health/link/', SecureLinkHealthView.as_view(), name='health-link'),
        path('health/unlink/', UnlinkHealthView.as_view(), name='health-unlink'),
        path('health/sync/', SyncHealthView.as_view(), name='health-sync'),
        path('readiness/today/', ReadinessTodayView.as_view(), name='readiness-today'),
        path('readiness/preferences/', ReadinessPreferenceView.as_view(), name='readiness-preferences'),
        path('readiness/check-in/', ReadinessCheckInView.as_view(), name='readiness-check-in'),
        path('readiness/data/', ReadinessDataView.as_view(), name='readiness-data'),
        path('readiness/notice/ack/', ReadinessNoticeAckView.as_view(), name='readiness-notice-ack'),
        path('readiness/challenge/<int:competition_id>/', ChallengeReadinessSettingView.as_view(), name='readiness-challenge-setting'),
        path('celery/tasks/', CeleryQueryView.as_view(), name='celery-task-list'),
        path('celery/tasks/<str:task_id>/', CeleryQueryView.as_view(), name='celery-task-status'),
        path('celery/', CeleryQueryView.as_view(), name='celery-task-run'),
        path('drill-instructor/config/<int:pk>/test/', DrillInstructorTestMessageView.as_view(), name='drill-config-test'),
        path('site-settings/', SiteSettingsView.as_view(), name='site-settings'),
        path('points-factors/', PointsFactorsView.as_view(), name='points-factors'),
        path('push/status/', PushStatusView.as_view(), name='push-status'),
        path('push/subscribe/', PushSubscribeView.as_view(), name='push-subscribe'),
        path('push/unsubscribe/', PushUnsubscribeView.as_view(), name='push-unsubscribe'),
        path('push/test/', PushTestView.as_view(), name='push-test'),
        path('version/', ReleaseVersionView.as_view(), name='release-version'),
        path('apk-version/', ApkVersionView.as_view(), name='apk-version'),
        path('token/', ThrottledTokenObtainPairView.as_view(), name='token-initial'),
        path('token/refresh/', ThrottledTokenRefreshView.as_view(), name='token-refresh'),
        path('token/logout/', CookieTokenLogoutView.as_view(), name='token-logout'),
        path('password-reset/request/', PasswordResetView.as_view(), name='password-reset'),
        path('password-reset/confirm/', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
        path('email-verify/confirm/', EmailVerifyConfirmView.as_view(), name='email-verify-confirm'),
        path('email-verify/resend/', EmailVerifyResendView.as_view(), name='email-verify-resend'),
    ])),
    path('admin/', admin.site.urls),
]


admin.site.site_header = 'Backend Admin Panel'
admin.site.site_title = 'Workout Challenge Backend'
admin.site.index_title = 'Welcome to the Workout Challenge Backend'
