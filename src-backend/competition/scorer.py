import datetime
import logging
from decimal import Decimal

from django.apps import apps
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from custom_user.point_recalc import bump_stats_generation, recap_goal, trigger_recalc_points

logger = logging.getLogger(__name__)

_SPORT_FACTORS_CACHE_KEY = "sport-points-factors"


def get_sport_factors() -> dict:
    """Site-wide per-activity-type point multipliers (SiteSettings).

    Read on every scored workout, so cache briefly - the admin edit path
    (``apply_sport_factor_changes``) invalidates on change.
    """
    factors = cache.get(_SPORT_FACTORS_CACHE_KEY)
    if factors is None:
        from site_settings.models import SiteSettings
        factors = SiteSettings.get_solo().points_sport_factors or {}
        cache.set(_SPORT_FACTORS_CACHE_KEY, factors, 60)
    return factors


def _include_workout_for_goal(goal, workout) -> bool:
    return bool(goal.count_steps_as_walks or getattr(workout, "sport_type", None) != "Steps")


def sport_factor(sport_type, factors=None) -> float:
    """Multiplier for one sport type; 1.0 (neutral) when unset/invalid."""
    factors = get_sport_factors() if factors is None else factors
    try:
        return float(factors.get(sport_type, 1.0))
    except (TypeError, ValueError, AttributeError):
        return 1.0


_POINTS_QUANTUM = Decimal("0.01")


def quantize_points(value) -> Decimal:
    """Round a computed score to the 2dp the Points columns store.

    Points.points_raw is Decimal(2dp) while the formula yields a float, so
    comparing the unrounded float with the stored value never matches and
    the "changed?" guards rewrite every row. Quantize once here so the
    computed and stored values are the same number.
    """
    return Decimal(str(value)).quantize(_POINTS_QUANTUM)


def _calculate_points_raw(goal, workout, user, factors=None):
    goal_metric = goal.metric
    goal_target = float(goal.goal)

    if goal_metric == 'min':
        if workout.duration is None or workout.duration == '':
            points = 0
        else:
            points = float(workout.duration.total_seconds()) / 60 / goal_target
    elif goal_metric == 'num':
        points = 1 / goal_target
    elif goal_metric == 'kcal':
        if workout.kcal is None or workout.kcal == '':
            points = 0
        else:
            points = float(workout.kcal) / (goal_target * float(user.scaling_kcal))
    elif goal_metric == 'km':
        km = _km_for_points(goal, workout)
        if not km:
            points = 0
        else:
            points = km / (goal_target * float(user.scaling_distance))
    elif goal_metric == 'kj':
        if workout.kcal is None or workout.kcal == '':
            points = 0
        else:
            points = float(workout.kcal) * 4.18 / (goal_target * float(user.scaling_kcal))
    else:
        # Explicit instead of an UnboundLocalError on `points` below.
        raise ValueError(f"Unknown goal metric {goal_metric!r} on goal {goal.pk}")
    return quantize_points(points * 100 * sport_factor(workout.sport_type, factors))


def _km_for_points(goal, workout):
    """Ski-week kilometre goals use downhill km. Every other goal uses the session total."""
    from workouts.ski_distance import SKI_SPORTS, downhill_km, uses_downhill
    competition = getattr(goal, "competition", None)
    if uses_downhill(competition) and getattr(workout, "sport_type", None) in SKI_SPORTS:
        return downhill_km(workout) or 0
    if workout.distance is None or workout.distance == "":
        return 0
    return float(workout.distance)


def _local_calendar_day(start):
    """Site-timezone calendar date of a workout start."""
    if start is None:
        return None
    if timezone.is_aware(start):
        return timezone.localtime(start).date()
    return start.date()


def competition_covers_workout(competition, start) -> bool:
    """Whether this workout counts for the challenge.

    Dates on a normal challenge are the site-timezone calendar days from
    ``start_date`` through ``end_date``. A ski week also counts the
    workout when it falls inside the resort-timezone window, so the first
    hour of opening day (still the previous date in London or UTC) is not
    saved with no points.
    """
    day = _local_calendar_day(start)
    if day is not None and competition.start_date <= day <= competition.end_date:
        return True
    if start is None:
        return False
    from django.core.exceptions import ObjectDoesNotExist
    try:
        campaign = competition.skiweek
    except ObjectDoesNotExist:
        return False
    if campaign is None or not campaign.enabled:
        return False
    from .skiweek import as_aware, challenge_bounds
    window_start, window_end = challenge_bounds(campaign)
    instant = as_aware(start)
    return window_start <= instant < window_end


def competitions_covering_workout(user, start):
    """Challenges this athlete belongs to that should score ``start``."""
    if user is None or start is None:
        return []
    covered = []
    for competition in user.my_competitions.select_related("skiweek").prefetch_related("activitygoal_set"):
        if competition_covers_workout(competition, start):
            covered.append(competition)
    return covered


def _bust_stats_cache_for(user):
    """Invalidate the cached stats snapshots of every competition the
    user participates in - a logged/changed/deleted workout must show up
    on the challenge page immediately, not after the 30s cache window."""
    bump_stats_generation(user.my_competitions.values_list("pk", flat=True))


def apply_sport_factor_changes(old_factors: dict, new_factors: dict):
    """Re-score after the admin edited per-activity-type point factors.

    Recomputes ``points_raw`` for every Points row whose workout's sport
    type changed factor, then enqueues the cap recalc per affected
    (user, goal) pair. Admin edits are rare, so the full scan is fine.
    """
    def _norm(factors, sport):
        try:
            return float(factors.get(sport, 1.0))
        except (TypeError, ValueError):
            return 1.0

    changed_sports = {
        s for s in set(old_factors) | set(new_factors)
        if _norm(old_factors, s) != _norm(new_factors, s)
    }
    cache.delete(_SPORT_FACTORS_CACHE_KEY)
    if not changed_sports:
        return

    Points = apps.get_model('competition', 'Points')
    RecalcRequest = apps.get_model('custom_user', 'RecalcRequest')

    recalc_pairs = set()
    rows_to_update = []
    rows = Points.objects.filter(
        workout__sport_type__in=changed_sports,
    ).select_related('workout', 'goal', 'workout__user')
    for row in rows:
        new_raw = _calculate_points_raw(row.goal, row.workout, row.workout.user, factors=new_factors)
        # Both sides are 2dp Decimals now, so unchanged rows are skipped.
        if row.points_raw != new_raw or row.points_capped != new_raw:
            row.points_raw = new_raw
            row.points_capped = new_raw
            rows_to_update.append(row)
        recalc_pairs.add((row.workout.user_id, row.goal_id))

    if rows_to_update:
        Points.objects.bulk_update(rows_to_update, ['points_raw', 'points_capped'], batch_size=500)

    # in_bulk: one query instead of one per recalc pair.
    ActivityGoal = apps.get_model('competition', 'ActivityGoal')
    goal_map = ActivityGoal.objects.filter(
        pk__in={goal_id for _, goal_id in recalc_pairs},
    ).select_related('competition').in_bulk()
    RecalcRequest.objects.bulk_create([
        RecalcRequest(
            user_id=user_id, goal_id=goal_id,
            start_datetime=goal_map[goal_id].competition.start_date,
        )
        for user_id, goal_id in recalc_pairs
    ])
    trigger_recalc_points()
    logger.info("Sport factor change (%s) re-scored %s point rows, %s recalc pairs",
                sorted(changed_sports), len(rows_to_update), len(recalc_pairs))


def score_workout(instance, *, new, changes):
    """Public scoring entry: persist Points for a saved workout.

    Call this from the API serializer / syncs after ``Workout.save``.
    ``Workout.save(score=True)`` (the default) delegates here so ORM
    creates used by tests and the three import connectors keep working.
    """
    trigger_workout_change(instance, new, changes)


def unscore_workout(instance):
    """Public scoring entry: drop Points for a workout about to be deleted."""
    trigger_workout_delete(instance)


def trigger_workout_delete(instance):
    RecalcRequest = apps.get_model('custom_user', 'RecalcRequest')
    for points in instance.points_set.all():
        # Award-backed rows (photo/order bonus) have goal=None - they need
        # no cap recap, and RecalcRequest.goal is NOT NULL, so creating one
        # would crash the whole delete with an IntegrityError.
        if points.goal_id is None:
            continue
        RecalcRequest(user=instance.user, goal_id=points.goal_id, start_datetime=instance.start_datetime).save()
    logger.info("Workout %s deletion triggered point cap recalc after %s", instance.pk, instance.start_datetime.isoformat())

    _bust_stats_cache_for(instance.user)
    trigger_recalc_points()


def trigger_workout_change(instance, new, changes):

    # No-op saves (hourly syncs re-save every known activity even when
    # nothing changed) must not bust the stats caches or enqueue a
    # recalc - that would invalidate every challenge snapshot for nothing.
    if not new and not changes:
        return

    RecalcRequest = apps.get_model('custom_user', 'RecalcRequest')
    Points = apps.get_model('competition', 'Points')
    # Hoisted once per save instead of one cache/DB read per goal.
    factors = get_sport_factors()

    if new:
        # newly created workout - add point entries
        start_datetime = datetime.datetime.strptime(instance.start_datetime, '%Y-%m-%dT%H:%M:%SZ') if type(instance.start_datetime) is str else instance.start_datetime
        new_points = []
        new_requests = []
        for competition in competitions_covering_workout(instance.user, start_datetime):
            for goal in competition.activitygoal_set.all():
                if not _include_workout_for_goal(goal, instance):
                    continue
                try:
                    points = _calculate_points_raw(goal=goal, workout=instance, user=instance.user, factors=factors)
                except (ValueError, ZeroDivisionError, TypeError):
                    logger.exception("Skipping goal %s while scoring workout %s", goal.pk, instance.pk)
                    continue
                new_points.append(Points(goal=goal, workout=instance, points_raw=points, points_capped=points))
                new_requests.append(RecalcRequest(user=instance.user, goal=goal, start_datetime=start_datetime))
        if new_points:
            Points.objects.bulk_create(new_points)
        if new_requests:
            RecalcRequest.objects.bulk_create(new_requests)

        # hand off to the AI Drill Instructor (no-op if no competition
        # for this workout has it enabled). Imported lazily to avoid a
        # circular import with apps.get_model at import time. Enqueued on
        # commit so a worker cannot pick the task up before the workout row
        # (and its Points) are visible; outside a transaction it fires now.
        def _enqueue_comment(workout_pk=instance.pk):
            try:
                from drill_instructor.tasks import post_workout_comment
                post_workout_comment.delay(workout_pk)
            except Exception:  # noqa: BLE001 - never block workout saves on instructor plumbing
                logger.exception("Drill Instructor: failed to enqueue comment for workout %s", workout_pk)
        transaction.on_commit(_enqueue_comment)
    else:
        # updated existing workout
        # check if relevant field was changed
        metric_change_lst = []
        if 'start_datetime' in changes:
            metric_change_lst.extend(['min', 'num', 'kcal', 'km', 'kj'])
        if 'duration' in changes:
            metric_change_lst.extend(['min'])
        if 'kcal' in changes:
            metric_change_lst.extend(['kcal', 'kj'])
        if 'distance' in changes or 'downhill_km' in changes:
            metric_change_lst.extend(['km'])
        if 'sport_type' in changes:
            metric_change_lst.extend(['min', 'num', 'kcal', 'km', 'kj'])

        recalc_start_datetime = changes.get('start_datetime', [instance.start_datetime])[0]
        # select_related: goal is dereferenced per row in the filter.
        points_to_update = []
        points_to_delete = []
        requests = []
        for recalc_points in instance.points_set.all().select_related('goal'):
            if recalc_points.goal is None:
                continue
            if not _include_workout_for_goal(recalc_points.goal, instance):
                points_to_delete.append(recalc_points.pk)
                continue
            if recalc_points.goal.metric not in metric_change_lst:
                continue
            points = _calculate_points_raw(goal=recalc_points.goal, workout=instance, user=instance.user, factors=factors)
            recalc_points.points_raw = points
            recalc_points.points_capped = points
            points_to_update.append(recalc_points)
            requests.append(RecalcRequest(user=instance.user, goal=recalc_points.goal, start_datetime=recalc_start_datetime))
        if points_to_delete:
            Points.objects.filter(pk__in=points_to_delete).delete()
        if points_to_update:
            Points.objects.bulk_update(points_to_update, ['points_raw', 'points_capped'], batch_size=500)
        if requests:
            RecalcRequest.objects.bulk_create(requests)
        if 'start_datetime' in changes or 'sport_type' in changes:
            _resync_workout_competition_points(instance, factors=factors)

    # Avoid logging the full changes dict - it contains all fields,
    # which is more than we need for an audit trail.
    if new:
        logger.info("Workout (%s) update triggered point cap recalc - NEW ENTRY", instance.pk)
    else:
        changed_fields = list(changes.keys()) if isinstance(changes, dict) else []
        logger.info("Workout (%s) update triggered point cap recalc - EXISTING CHANGED (%s)",
                    instance.pk, changed_fields)

    _bust_stats_cache_for(instance.user)
    trigger_recalc_points()
    try:
        from .squad_boost import evaluate_active_boosts_for_workout
        evaluate_active_boosts_for_workout(instance)
    except Exception:
        logger.exception("Squad Boost evaluation failed for workout %s", instance.pk)


def _resync_workout_competition_points(workout, factors=None):
    """Drop out-of-window goal points and mint missing in-window rows."""
    Points = apps.get_model("competition", "Points")
    RecalcRequest = apps.get_model("custom_user", "RecalcRequest")
    start = workout.start_datetime
    if start is None or workout.user_id is None:
        return
    factors = factors if factors is not None else get_sport_factors()
    in_window = competitions_covering_workout(workout.user, start)
    in_ids = {competition.pk for competition in in_window}
    for row in list(workout.points_set.filter(goal__isnull=False).select_related("goal")):
        if row.goal.competition_id not in in_ids or not _include_workout_for_goal(row.goal, workout):
            row.delete()
    new_points = []
    new_requests = []
    for competition in in_window:
        for goal in competition.activitygoal_set.all():
            if not _include_workout_for_goal(goal, workout):
                continue
            if Points.objects.filter(goal=goal, workout=workout).exists():
                continue
            points = _calculate_points_raw(goal=goal, workout=workout, user=workout.user, factors=factors)
            new_points.append(Points(goal=goal, workout=workout, points_raw=points, points_capped=points))
            new_requests.append(RecalcRequest(user=workout.user, goal=goal, start_datetime=start))
    if new_points:
        Points.objects.bulk_create(new_points, ignore_conflicts=True)
    if new_requests:
        RecalcRequest.objects.bulk_create(new_requests)


def challenge_start_datetime(competition):
    """Aware midnight of the challenge start in the site timezone."""
    return timezone.make_aware(datetime.datetime.combine(competition.start_date, datetime.time.min))


def recompute_raw_points_for_goal(goal):
    """Rewrite each Points row's raw score from its own workout.

    Must not reuse a related-manager cache (stale after adding/removing
    Steps rows) and must not share one Workout instance across rows —
    that was writing the same points onto every activity after a goal
    edit.
    """
    Points = apps.get_model('competition', 'Points')
    factors = get_sport_factors()
    rows_to_update = []
    for row in Points.objects.filter(goal=goal).select_related('workout', 'workout__user').iterator(chunk_size=500):
        workout = row.workout
        if workout is None:
            continue
        new_raw = _calculate_points_raw(goal, workout, workout.user, factors=factors)
        # Both sides are 2dp Decimals now, so unchanged rows are skipped.
        if row.points_raw != new_raw or row.points_capped is None or row.points_capped != new_raw:
            row.points_raw = new_raw
            row.points_capped = new_raw
            rows_to_update.append(row)
    if rows_to_update:
        Points.objects.bulk_update(rows_to_update, ['points_raw', 'points_capped'], batch_size=500)
    return len(rows_to_update)


def rescore_activity_goal(goal):
    """Recompute raw points from workouts, then apply caps immediately.

    Used by the management command to repair a challenge that was
    flattened by a previous goal-edit recap.
    """
    n = recompute_raw_points_for_goal(goal)
    recap_goal(goal, from_datetime=challenge_start_datetime(goal.competition))
    bump_stats_generation([goal.competition_id])
    return n


def trigger_goal_change(instance, new, changes):
    RecalcRequest = apps.get_model('custom_user', 'RecalcRequest')
    Points = apps.get_model('competition', 'Points')
    Workout = apps.get_model('workouts', 'Workout')
    if new:
        # newly created goal - add point entries
        workout_lst = Workout.objects.filter(start_datetime__gte=instance.competition.start_date, start_datetime__lte=instance.competition.end_date + datetime.timedelta(days=1), user__in=instance.competition.user.all()).select_related('user')
        if instance.count_steps_as_walks is False:
            workout_lst = workout_lst.exclude(sport_type='Steps')
        factors = get_sport_factors()
        new_points = []
        new_requests = []
        for workout in workout_lst:
            points = _calculate_points_raw(goal=instance, workout=workout, user=workout.user, factors=factors)
            new_points.append(Points(goal=instance, workout=workout, points_raw=points, points_capped=points))
            new_requests.append(RecalcRequest(user=workout.user, goal=instance, start_datetime=workout.start_datetime))
        if new_points:
            Points.objects.bulk_create(new_points)
        if new_requests:
            RecalcRequest.objects.bulk_create(new_requests)
        recap_goal(instance)
    else:
        # Name-only edits don't change scoring.
        scoring_changes = {k: v for k, v in changes.items() if k != 'name'}
        if not scoring_changes:
            return

        if 'count_steps_as_walks' in scoring_changes:
            # add steps
            if scoring_changes['count_steps_as_walks'][1]:
                factors = get_sport_factors()
                new_points = []
                for workout in Workout.objects.filter(start_datetime__gte=instance.competition.start_date, start_datetime__lte=instance.competition.end_date + datetime.timedelta(days=1), user__in=instance.competition.user.all(), sport_type='Steps').select_related('user'):
                    points = _calculate_points_raw(goal=instance, workout=workout, user=workout.user, factors=factors)
                    new_points.append(Points(goal=instance, workout=workout, points_raw=points, points_capped=points))
                if new_points:
                    Points.objects.bulk_create(new_points)
            # remove steps
            else:
                instance.points_set.filter(workout__sport_type='Steps').delete()

        # Target / metric / step-counting change the raw formula. Cap-only
        # edits leave points_raw alone. Either way recap from day 1 of
        # the challenge so the whole duration uses the new rules.
        if {'metric', 'goal', 'count_steps_as_walks'} & scoring_changes.keys():
            recompute_raw_points_for_goal(instance)

        start_dt = challenge_start_datetime(instance.competition)
        RecalcRequest.objects.bulk_create([
            RecalcRequest(user=user, goal=instance, start_datetime=start_dt)
            for user in instance.competition.user.all()
        ])
        # Recap now so a 30s Celery throttle cannot leave the field on
        # uncapped raw (which then all hit the same daily cap later).
        recap_goal(instance, from_datetime=start_dt)
        bump_stats_generation([instance.competition_id])

    trigger_recalc_points()


def trigger_competition_change(instance, new, changes):
    Points = apps.get_model('competition', 'Points')
    RecalcRequest = apps.get_model('custom_user', 'RecalcRequest')
    Workout = apps.get_model('workouts', 'Workout')

    # newly created competitions are ignored as only relevant if new goals are created
    # only catching changes of the start_date and end_date below

    if 'start_date' in changes:
        if changes['start_date'][1] < changes['start_date'][0]:
            # add point entries before changes['start_date'][0] till [1]
            factors = get_sport_factors()
            new_points = []
            new_requests = []
            workouts = Workout.objects.filter(start_datetime__gte=changes['start_date'][1], start_datetime__lte=changes['start_date'][0], user__in=instance.user.all()).select_related('user')
            for goal in instance.activitygoal_set.all():
                for workout in workouts:
                    if not _include_workout_for_goal(goal, workout):
                        continue
                    points = _calculate_points_raw(goal=goal, workout=workout, user=workout.user, factors=factors)
                    new_points.append(Points(goal=goal, workout=workout, points_raw=points, points_capped=points))
                    new_requests.append(RecalcRequest(user=workout.user, goal=goal, start_datetime=workout.start_datetime))
            if new_points:
                Points.objects.bulk_create(new_points)
            if new_requests:
                RecalcRequest.objects.bulk_create(new_requests)
            logger.info("Competition %s start_date extended %s → %s, triggering cap recalc", instance.pk, changes['start_date'][0], changes['start_date'][1])
        else:
            # remove point entries before changes['start_date'][1]
            points_to_delete = Points.objects.filter(goal__competition=instance, workout__start_datetime__lt=changes['start_date'][1])
            # Only (user, goal) pairs that actually lost points need a
            # recalc - not the full cartesian product of the deleted set.
            affected_pairs = set(points_to_delete.values_list('workout__user', 'goal').distinct())
            points_to_delete.delete()
            if affected_pairs:
                RecalcRequest.objects.bulk_create([
                    RecalcRequest(user_id=user_id, goal_id=goal_id, start_datetime=timezone.make_aware(datetime.datetime.combine(changes['start_date'][1], datetime.time.min)))
                    for user_id, goal_id in affected_pairs
                ])
            logger.info("Competition %s start_date shortened %s → %s, triggering cap recalc", instance.pk, changes['start_date'][0], changes['start_date'][1])

        trigger_recalc_points()

    if 'end_date' in changes:
        if changes['end_date'][1] > changes['end_date'][0]:
            # add point entries after changes['end_date'][0] till [1]
            factors = get_sport_factors()
            new_points = []
            new_requests = []
            workouts = Workout.objects.filter(start_datetime__gte=changes['end_date'][0] + datetime.timedelta(days=1), start_datetime__lte=changes['end_date'][1] + datetime.timedelta(days=1), user__in=instance.user.all()).select_related('user')
            for goal in instance.activitygoal_set.all():
                for workout in workouts:
                    if not _include_workout_for_goal(goal, workout):
                        continue
                    points = _calculate_points_raw(goal=goal, workout=workout, user=workout.user, factors=factors)
                    new_points.append(Points(goal=goal, workout=workout, points_raw=points, points_capped=points))
                    new_requests.append(RecalcRequest(user=workout.user, goal=goal, start_datetime=workout.start_datetime))
            if new_points:
                Points.objects.bulk_create(new_points)
            if new_requests:
                RecalcRequest.objects.bulk_create(new_requests)
            logger.info("Competition %s end_date extended %s → %s, triggering cap recalc", instance.pk, changes['end_date'][0], changes['end_date'][1])
        else:
            # remove point entries after changes['end_date'][1]
            points_to_delete = Points.objects.filter(goal__competition=instance, workout__start_datetime__gt=changes['end_date'][1])
            # Mirror the start_date branch: the deleted rows may have been
            # the ones eating a weekly cap, so the remaining rows of that
            # week need recapping - from the Monday of the new last week.
            affected_pairs = set(points_to_delete.values_list('workout__user', 'goal').distinct())
            points_to_delete.delete()
            if affected_pairs:
                new_end = changes['end_date'][1]
                week_start = new_end - datetime.timedelta(days=new_end.weekday())
                RecalcRequest.objects.bulk_create([
                    RecalcRequest(user_id=user_id, goal_id=goal_id, start_datetime=timezone.make_aware(datetime.datetime.combine(week_start, datetime.time.min)))
                    for user_id, goal_id in affected_pairs
                ])
            logger.info("Competition %s end_date shortened %s → %s, triggering cap recalc", instance.pk, changes['end_date'][0], changes['end_date'][1])

        trigger_recalc_points()


def trigger_user_change(instance, new, changes):
    Points = apps.get_model('competition', 'Points')
    RecalcRequest = apps.get_model('custom_user', 'RecalcRequest')

    # check if user leaves or joins a competition
    if 'my_competitions' in changes:
        # instance user obj / changes = pk_set comp id to add/remove
        if changes['my_competitions'][0] is None:
            # add/join competition
            Workout = apps.get_model('workouts', 'Workout')
            Competition = apps.get_model('competition', 'Competition')
            factors = get_sport_factors()
            new_points = []
            new_requests = []
            for competition in Competition.objects.filter(pk__in=changes['my_competitions'][1]).prefetch_related('activitygoal_set'):
                workout_lst = Workout.objects.filter(user=instance, start_datetime__gte=competition.start_date, start_datetime__lte=competition.end_date + datetime.timedelta(days=1))
                for goal in competition.activitygoal_set.all():
                    for workout in workout_lst:
                        if not _include_workout_for_goal(goal, workout):
                            continue
                        points = _calculate_points_raw(goal=goal, workout=workout, user=instance, factors=factors)
                        new_points.append(Points(goal=goal, workout=workout, points_raw=points, points_capped=points))
                    new_requests.append(RecalcRequest(user=instance, goal=goal, start_datetime=challenge_start_datetime(competition)))
            if new_points:
                Points.objects.bulk_create(new_points)
            if new_requests:
                RecalcRequest.objects.bulk_create(new_requests)
            logger.info("User %s joined competitions %s, triggering cap recalc", instance.pk, changes['my_competitions'][1])
        else:
            # remove/leave competition
            left = changes['my_competitions'][0]
            Points.objects.filter(
                Q(goal__competition__in=left) | Q(award__competition__in=left),
                workout__user=instance,
            ).delete()
            # The departed user must vanish from the cached leaderboard
            # now, not at the next 30s TTL expiry.
            bump_stats_generation(left)
            logger.info("User %s left competitions %s, not triggering cap recalc", instance.pk, changes['my_competitions'][0])

        trigger_recalc_points()

    # check if equalizing / scaling factors were changed
    if 'scaling_distance' in changes or 'scaling_kcal' in changes:
        goal_metrics = (['km'] if 'scaling_distance' in changes else []) + (['kcal', 'kj'] if 'scaling_kcal' in changes else [])
        # select_related: goal and workout are dereferenced per row.
        recalc_points = Points.objects.filter(goal__metric__in=goal_metrics, workout__user=instance).select_related('goal', 'workout')

        factors = get_sport_factors()
        points_to_update = []
        requests = []
        for recalc_point in recalc_points:
            points = _calculate_points_raw(goal=recalc_point.goal, workout=recalc_point.workout, user=instance, factors=factors)
            recalc_point.points_raw = points
            recalc_point.points_capped = points
            points_to_update.append(recalc_point)
            requests.append(RecalcRequest(user=instance, goal=recalc_point.goal, start_datetime=recalc_point.workout.start_datetime))
        if points_to_update:
            Points.objects.bulk_update(points_to_update, ['points_raw', 'points_capped'], batch_size=500)
        if requests:
            RecalcRequest.objects.bulk_create(requests)

        logger.info("User %s scaling factors %s changed, triggering cap recalc", instance.pk, goal_metrics)


PHOTO_BONUS_POINTS = 10
PHOTO_AWARD_NAME = "Photo"
ORDER_BONUS_POINTS = 5
ORDER_AWARD_NAME = "Order"


def _get_or_create_bonus_award(competition, name, reward_points):
    """get_or_create the flat-bonus award, safe against concurrent first
    grants (unique constraint on (competition, name)): on a collision the
    other process already created it - refetch instead of crashing."""
    from django.db import IntegrityError
    Award = apps.get_model("competition", "Award")
    try:
        award, _ = Award.objects.get_or_create(
            competition=competition,
            name=name,
            defaults={
                "sport": "GROUP_ANY",
                "threshold": 1,
                "period": "day",
                "reward_points": reward_points,
            },
        )
    except IntegrityError:
        award = Award.objects.get(competition=competition, name=name)
    return award


def grant_photo_bonus(workout, competition):
    """Deprecated compatibility hook; photos no longer create flat points.

    Keep this function as a no-op for old callers during rollout. Existing
    Award-backed Points rows are intentionally left untouched, so historical
    totals and attribution remain stable.
    """
    return None


def grant_order_bonus(workout, competition):
    """Add a flat +5 when the athlete completes today's daily order.

    Same Award-backed Points row as the photo bonus so goal rescores
    leave it alone and the Board still attributes it to this challenge.
    One row per (award, workout); ``mark_order_complete`` only grants
    once per athlete per day.
    """
    if workout is None or competition is None:
        return None
    award = _get_or_create_bonus_award(competition, ORDER_AWARD_NAME, ORDER_BONUS_POINTS)
    Points = apps.get_model("competition", "Points")
    row, _created = Points.objects.get_or_create(
        award=award,
        workout=workout,
        defaults={
            "goal": None,
            "points_raw": ORDER_BONUS_POINTS,
            "points_capped": ORDER_BONUS_POINTS,
        },
    )
    bump_stats_generation([competition.pk])
    return row


LISTEN_AWARD_NAME = "Listened"


def grant_listen_bonus(workout, competition, points):
    """Optional flat bonus when an owner turns on "listened to the coach".

    Off unless that challenge's readiness setting says otherwise. Separate
    award from the existing order +5, so leaving the setting off does not
    change anyone's points. One row per workout.
    """
    if workout is None or competition is None:
        return None
    try:
        points = int(points)
    except (TypeError, ValueError):
        return None
    if points <= 0:
        return None
    award = _get_or_create_bonus_award(competition, LISTEN_AWARD_NAME, points)
    if award.reward_points != points:
        award.reward_points = points
        award.save(update_fields=["reward_points"])
    Points = apps.get_model("competition", "Points")
    row, _created = Points.objects.get_or_create(
        award=award,
        workout=workout,
        defaults={
            "goal": None,
            "points_raw": points,
            "points_capped": points,
        },
    )
    bump_stats_generation([competition.pk])
    return row


def grant_squad_boost_bonus(workout, competition, points, boost_id):
    """Flat bonus awarded to qualifying workouts when a Squad Boost unlocks."""
    if workout is None or competition is None:
        return None
    try:
        points = int(points)
    except (TypeError, ValueError):
        return None
    if points <= 0:
        return None
    name = f"Squad Boost #{boost_id}"[:60]
    award = _get_or_create_bonus_award(competition, name, points)
    if award.reward_points != points:
        award.reward_points = points
        award.save(update_fields=["reward_points"])
    Points = apps.get_model("competition", "Points")
    row, _created = Points.objects.get_or_create(
        award=award,
        workout=workout,
        defaults={
            "goal": None,
            "points_raw": points,
            "points_capped": points,
        },
    )
    bump_stats_generation([competition.pk])
    return row
