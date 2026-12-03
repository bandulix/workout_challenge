import logging
import requests
import time, datetime

logger = logging.getLogger(__name__)

from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.utils import timezone
from workout_challenge.celery import app, is_task_already_executing
from django.db.models import Q

from workouts.models import Workout, find_duplicate_workout
from workouts.sport_types import normalize_sport_type
from .api_rate_limiter import strava_api_monitor, RateLimitExceeded  # Import to trigger initialization
from .token_crypto import decrypt_token, encrypt_token

def _map_sport_type(strava_sport_type):
    # Strava's own names (AlpineSki) pass through. Legacy and watch
    # spellings (Ski, DownhillSkiing) go through the shared alias table
    # so a ski day is not stored as a generic Workout and dropped from
    # the piste.
    mapped, _matched = normalize_sport_type(strava_sport_type)
    return mapped


def _activity_start(activity):
    raw = activity.get('start_date') or activity.get('start_date_local')
    if not raw:
        return None
    try:
        text = str(raw).replace('Z', '+00:00')
        return datetime.datetime.fromisoformat(text)
    except (ValueError, TypeError):
        return None


def _activity_duration(activity):
    # moving_time is the workout; elapsed_time is the fallback when
    # Strava omitted moving_time (some indoor / manually-started sessions).
    seconds = activity.get('moving_time') or activity.get('elapsed_time')
    if not seconds:
        return None
    try:
        return datetime.timedelta(seconds=int(seconds))
    except (TypeError, ValueError):
        return None

# Every outbound Strava request gets a hard timeout so a hung Strava
# API can't park a Celery worker (or the gunicorn worker serving the
# interactive link/sync endpoints) forever.
STRAVA_HTTP_TIMEOUT = 15


def _get_refresh_token(user):
    """Return the user's Strava refresh token, transparently handling
    both encrypted-at-rest values and legacy plaintext ones (pre-
    encryption rows are re-saved encrypted on first successful use)."""
    return decrypt_token(user.strava_refresh_token)


def _seconds_until_next_interval():
    current_time = time.localtime()
    minutes = current_time.tm_min
    seconds = current_time.tm_sec

    # Calculate the next interval (15, 30, 45, or 0 of the next hour)
    next_interval = (minutes // 15 + 1) * 15
    if next_interval == 60:  # Handle the case where it rolls over to the next hour
        next_interval = 0

    # Calculate the seconds until the next interval
    seconds_until = (next_interval - minutes) * 60 - seconds
    if next_interval == 0:  # Adjust for the next hour
        seconds_until += 3600

    return seconds_until


@app.task(bind=True, time_limit=60 * 60 * 3, max_retries=10)  # 3 hour time limit
def daily_strava_sync(self, refresh_all=False):
    if is_task_already_executing('daily_strava_sync'):
        return 'Task already executing. Skipping.'

    CustomUser = get_user_model()
    user_lst = CustomUser.objects.filter(
        strava_refresh_token__isnull=False,
        is_active=True
    )
    if refresh_all is False:
        # Per-user throttle: beat runs this task hourly, so users synced
        # within the last 55 minutes are skipped (55 < 60 guarantees nobody
        # misses a cycle to scheduler jitter). Effect: everyone syncs
        # roughly every 60 minutes.
        user_lst = user_lst.filter(
            Q(strava_last_synced_at__lt=timezone.now() - datetime.timedelta(minutes=55)) |
            Q(strava_last_synced_at__isnull=True)
        )
    user_lst = user_lst.order_by('strava_last_synced_at', 'pk')

    # Log pks/usernames only - email addresses are PII and shouldn't
    # land in container logs.
    user_lst_names = [{'pk': i.pk, 'username': i.username} for i in user_lst]
    logger.info('Syncing Strava for %s users', len(user_lst))

    for user in user_lst:
        try:
            sync_strava(user__id=user.id)
        except RateLimitExceeded as exc:
            sleep_time = _seconds_until_next_interval() + 60
            logger.info('Strava sync rate limit exceeded - sleeping %s min', sleep_time // 60)
            raise self.retry(exc=exc, countdown=sleep_time) from exc  # retry in next Strava 15min api period
        except Exception:
            logger.exception('Strava sync failed for user %s', user.pk)

    logger.info('Finished syncing Strava.')
    return user_lst_names



@app.task(bind=True)
def sync_strava(self, user__id, start_datetime=None):
    CustomUser = get_user_model()
    user = CustomUser.objects.get(id=user__id)

    # One activity source per user: when Garmin is the selected provider,
    # Strava must not import - the same activities would arrive twice.
    # Checked before any cache/Strava API access so it costs nothing.
    if user.get_activity_source() != 'strava':
        logger.info('User %s - Strava sync skipped: Strava is not the selected activity source', user__id)
        user.strava_last_synced_at = timezone.now()
        user.save(update_fields=['strava_last_synced_at'])
        return {'user': user__id, 'skipped': 'strava is not the selected activity source'}

    access_token = cache.get(f"strava_access_token_{user__id}")

    cnt_new_strava_activities = 0
    cnt_updated_strava_activities = 0
    cnt_duplicate_strava_activities = 0

    if strava_api_monitor.ok_workout_requests() is False:
        raise RateLimitExceeded("No Strava Workout API requests allowed anymore to keep enough balance for user linkage")

    # refresh access token if expired
    if access_token is None:
        refresh_token = _get_refresh_token(user)
        from site_settings.models import resolve_strava_settings
        strava_cfg = resolve_strava_settings()
        client_id = strava_cfg["client_id"]
        client_secret = strava_cfg["client_secret"]

        response = requests.post(
            url='https://www.strava.com/oauth/token',
            data={
                'client_id': client_id,
                'client_secret': client_secret,
                'grant_type': 'refresh_token',
                'refresh_token': refresh_token,
            },
            timeout=STRAVA_HTTP_TIMEOUT,
        )
        strava_api_monitor.log_request(response)
        response.raise_for_status()

        strava_tokens = response.json()
        access_token = strava_tokens.get('access_token', None)
        cache.set(f"strava_access_token_{user__id}", access_token, int(strava_tokens.get('expires_in', 21600)) - 60)

        # Persist the (possibly rotated) refresh token encrypted at
        # rest, transparently upgrading legacy plaintext rows on their
        # first successful use.
        new_refresh_token = strava_tokens.get('refresh_token') or refresh_token
        stored = user.strava_refresh_token or ''
        if new_refresh_token and (new_refresh_token != refresh_token or not stored.startswith('gAAAAA')):
            user.strava_refresh_token = encrypt_token(new_refresh_token)
            user.save(update_fields=['strava_refresh_token'])


    # get activities
    page = 1
    per_page = 200
    while True:
        if strava_api_monitor.ok_workout_requests() is False:
            raise RateLimitExceeded("No Strava Workout API requests allowed anymore to keep enough balance for user linkage")

        response = requests.get(
            url='https://www.strava.com/api/v3/athlete/activities',
            headers={
                'Authorization': f'Bearer {access_token}',
            },
            params={
                'after': None if start_datetime is None else int(start_datetime.timestamp()),
                'page': page,
                'per_page': per_page,
            },
            timeout=STRAVA_HTTP_TIMEOUT,
        )
        strava_api_monitor.log_request(response)
        response.raise_for_status()
        activities = response.json()

        # One bulk query per page instead of one get() per activity
        # (hourly syncs re-fetched every existing row individually).
        existing_map = Workout.objects.filter(
            strava_id__in=[a.get('id') for a in activities]
        ).in_bulk(field_name='strava_id')

        for activity in activities:
            try:
                activity_id = activity.get('id')
                start_dt = _activity_start(activity)
                duration = _activity_duration(activity)
                if activity_id is None or start_dt is None or duration is None:
                    logger.warning('User %s - skipping Strava activity %s (missing id/start/duration)', user__id, activity_id)
                    continue

                distance = activity.get('distance')
                props = {
                    'user': user,
                    'strava_id': activity_id,
                    'sport_type': _map_sport_type(activity.get('sport_type') or activity.get('type')),
                    'start_datetime': start_dt,
                    'duration': duration,
                    'distance': None if not distance else distance / 1_000,
                }
                from workouts.metrics import optional_activity_metrics
                from workouts.ski_distance import SKI_SPORTS, segment_downhill_km
                props.update(optional_activity_metrics(activity))
                if props["sport_type"] in SKI_SPORTS:
                    laps = segment_downhill_km(activity)
                    props["downhill_km"] = laps if laps is not None else props["distance"]

                # if existing workout - update activity details
                # (existing_map is deliberately NOT scoped to the syncing
                # user: the cross-account takeover guard relies on seeing
                # other users' rows; it covers every id on this page, so no
                # separate whole-table id set is needed)
                workout = existing_map.get(activity_id)
                if workout is not None:
                    # Never touch another user's workout: `strava_id` is
                    # unique across the whole table, so without this guard a
                    # sync would reassign (`props` contains `'user': user`)
                    # a workout owned by a different account to the
                    # currently syncing user - a cross-account workout
                    # takeover for any duplicated/legacy Strava linkage.
                    if workout.user_id == user.id:
                        for key, value in props.items():
                            setattr(workout, key, value)
                        workout.save()
                        cnt_updated_strava_activities += 1
                    continue

                # Cross-provider duplicate guard: the same activity may
                # already exist from Garmin or as a manual entry. Checked
                # before the details request so a duplicate also costs no
                # Strava API quota.
                dup = find_duplicate_workout(
                    user, props['start_datetime'], props['duration'],
                    provider='strava', sport_type=props.get('sport_type'),
                )
                if dup is not None:
                    if not dup.strava_id:
                        dup.strava_id = props.get('strava_id')
                        dup.save(update_fields=['strava_id'])
                    cnt_duplicate_strava_activities += 1
                    continue

                if strava_api_monitor.ok_workout_requests() is False:
                    raise RateLimitExceeded("No Strava Workout API requests allowed anymore to keep enough balance for user linkage")

                response = requests.get(
                    url=f'https://www.strava.com/api/v3/activities/{activity_id}',
                    headers={
                        'Authorization': f'Bearer {access_token}',
                    },
                    timeout=STRAVA_HTTP_TIMEOUT,
                )
                strava_api_monitor.log_request(response)
                response.raise_for_status()
                activity_details = response.json()

                avg_heart_rate = activity_details.get('average_heartrate', 0)
                props['kcal'] = kcal = activity_details.get('calories', activity_details.get('kilojoules', 0) / 4.18)
                props['strava_intensity_avg_watts'] = avg_watt = activity_details.get('average_watts', 0)
                from workouts.metrics import optional_activity_metrics
                props.update(optional_activity_metrics(activity_details))

                # estimate intensity
                max_heart_rate = 180
                moving = activity.get('moving_time') or activity.get('elapsed_time') or 60 * 30
                kcal_per_ten_minute = kcal / (max(moving, 60) / (60 * 10))
                if avg_heart_rate > max_heart_rate * 0.85 or kcal_per_ten_minute > 120 or avg_watt > 300:
                    props['intensity_category'] = 4
                elif avg_heart_rate > max_heart_rate * 0.70 or kcal_per_ten_minute > 90 or avg_watt > 275:
                    props['intensity_category'] = 3
                elif avg_heart_rate > max_heart_rate * 0.60 or kcal_per_ten_minute > 75 or avg_watt > 225:
                    props['intensity_category'] = 2
                else:
                    props['intensity_category'] = 1

                Workout.objects.create(**props)
                cnt_new_strava_activities += 1
            except RateLimitExceeded:
                raise
            except Exception:
                # One malformed Strava row must not abort the rest of this
                # user's page (that used to skip every later activity until
                # the bad one disappeared from Strava).
                logger.exception('User %s - Strava activity %s failed', user__id, activity.get('id'))

        if len(activities) < per_page:
            break
        page += 1

    strava_last_synced_at = timezone.now()
    user.strava_last_synced_at = strava_last_synced_at
    user.save(update_fields=['strava_last_synced_at'])
    logger.info('User %s - fetched %s new strava activities, updated %s existing, skipped %s cross-provider duplicates', user__id, cnt_new_strava_activities, cnt_updated_strava_activities, cnt_duplicate_strava_activities)

    return {'user': user__id, 'total_activities': (page - 1) * per_page + len(activities), 'new_activities': cnt_new_strava_activities, 'updated_activities': cnt_updated_strava_activities, 'duplicates_skipped': cnt_duplicate_strava_activities, 'sync_time': strava_last_synced_at}