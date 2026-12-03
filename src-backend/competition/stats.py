import datetime
import logging

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.apps import apps
from rest_framework.response import Response
from rest_framework import status

from django.db.models import Sum, Count, ExpressionWrapper, DurationField, F, Q, IntegerField
from django.db.models.functions import TruncDay, Now, ExtractDay

logger = logging.getLogger(__name__)


def _add_rank(data, key, enhance_dict, id_field, rank_field='rank', reverse=True):
    sorted_data = sorted(data, key=lambda x: x[key], reverse=reverse)
    rank = 0
    last_value = None
    user_lst = []
    for idx, item in enumerate(sorted_data, start=1):
        if item[key] != last_value:
            rank = idx
            last_value = item[key]
        sorted_data[idx-1] = {**item, rank_field: rank, **enhance_dict[item[id_field]]}
        enhance_dict[item[id_field]]['rank'] = rank
        enhance_dict[item[id_field]]['points'] = item[key]
        user_lst.append(item[id_field])
    for i in [i for i in enhance_dict.keys() if i not in user_lst]:
        sorted_data.append({**enhance_dict[i], rank_field: None, key: None})
        enhance_dict[i]['rank'] = None
        enhance_dict[i]['points'] = None
    return sorted_data


def _rank_map(totals):
    """Rank a {user_id: points} mapping competition-style: sorted
    descending, ties share the better rank (1, 2, 2, 4 ...)."""
    ranked = {}
    rank = 0
    last_value = None
    for idx, (uid, value) in enumerate(sorted(totals.items(), key=lambda kv: kv[1], reverse=True), start=1):
        if value != last_value:
            rank = idx
            last_value = value
        ranked[uid] = rank
    return ranked


def _compute_days_on_rank(competition_obj, timeseries_user, leaderboard_user, user_dict):
    """For how many consecutive days each participant has held their
    CURRENT rank ("on rank 1 for 12 days").

    Rebuilds the cumulative standings day by day from the daily points
    timeseries and counts backwards from the most recent day for as long
    as the user's daily rank equals today's rank. Days on which nobody
    had scored yet are skipped (an all-zero tie makes ranks meaningless -
    it neither extends nor breaks a streak). Only users with a current
    rank get an entry in the returned {user_id: days} mapping.
    """
    current_rank = {i['id']: i['rank'] for i in leaderboard_user if i.get('rank') is not None}
    if not current_rank:
        return {}

    today = timezone.localdate()
    first_day = competition_obj.start_date
    last_day = min(today, competition_obj.end_date)  # ranks freeze at the end date
    total_days = (last_day - first_day).days + 1
    if total_days <= 0:
        return {}

    member_ids = list(user_dict.keys())

    # Cumulative point totals per user per day (day 0 = competition start).
    cumulative = {}
    for uid in member_ids:
        per_day = timeseries_user.get(uid, {})
        running = 0
        totals = []
        for day_offset in range(total_days):
            days_ago = (today - (first_day + datetime.timedelta(days=day_offset))).days
            entry = per_day.get(days_ago)
            running += float((entry['total'] or 0) if entry else 0)
            totals.append(running)
        cumulative[uid] = totals

    # Walk backwards from the most recent day and extend each streak
    # while the daily rank matches the current one.
    still_counting = set(current_rank.keys())
    streaks = {uid: 0 for uid in still_counting}
    for day_offset in reversed(range(total_days)):
        if not still_counting:
            break
        day_totals = {uid: cumulative[uid][day_offset] for uid in member_ids}
        if all(t == 0 for t in day_totals.values()):
            continue
        ranked = _rank_map(day_totals)
        for uid in list(still_counting):
            if ranked.get(uid) == current_rank[uid]:
                streaks[uid] += 1
            else:
                still_counting.discard(uid)
    return streaks


def _stamp_crown_badges(competition_obj, user_dict):
    """Yesterday's Sambuca crown, including a shared tie, on each leaderboard row."""
    from datetime import timedelta
    from django.core.exceptions import ObjectDoesNotExist
    try:
        campaign = competition_obj.skiweek
    except ObjectDoesNotExist:
        campaign = None
    marks = {}
    if campaign is not None and campaign.enabled:
        from .crown_feed import crown_marks
        from .skiweek import resort_day
        today = resort_day(timezone.now(), campaign.timezone, campaign.day_cutoff_hour)
        marks = crown_marks(campaign, today - timedelta(days=1))
    for uid, value in user_dict.items():
        value["crown"] = marks.get(uid)


def get_competition_stats(competition, last_seven_days=False):
    CustomUser = apps.get_model('custom_user', 'CustomUser')
    Competition = apps.get_model('competition', 'Competition')
    Points = apps.get_model('competition', 'Points')
    Team = apps.get_model('competition', 'Team')

    # Custom query logic
    try:
        competition_obj = Competition.objects.select_related('owner').prefetch_related('user', 'activitygoal_set').get(id=competition)
    except Competition.DoesNotExist:
        return Response({"detail": "Competition not found."}, status=status.HTTP_404_NOT_FOUND)
    all_points = Points.objects.filter(Q(award__competition__id=competition) | Q(goal__competition_id=competition))

    day_from = day_to = None
    if last_seven_days:
        today = timezone.localdate()
        last_sunday = today - datetime.timedelta(days=today.weekday() + 1) if today.weekday() != 6 else today
        monday_before = last_sunday - datetime.timedelta(days=6)
        day_from, day_to = monday_before, last_sunday
        all_points = all_points.filter(workout__start_datetime__gte=monday_before, workout__start_datetime__lt=last_sunday + datetime.timedelta(days=1))

    # For SQLite
    if settings.DATABASES.get('default', {}).get('ENGINE') == 'django.db.backends.sqlite3':
        all_points_date = (
            all_points
            .annotate(date=TruncDay('workout__start_datetime'))
            .annotate(tmp_today=TruncDay(Now()))
            .annotate(tmp_start_date=TruncDay(F('workout__start_datetime')))
            .annotate(days_ago=ExpressionWrapper((F('tmp_today') - F('tmp_start_date')) / 86_400_000_000, output_field=IntegerField()))
        )
    # For Postgres
    else:
        all_points_date = (
            all_points
            .annotate(date=TruncDay('workout__start_datetime'))
            .annotate(days_ago_duration=ExpressionWrapper(TruncDay(Now()) - TruncDay(F('workout__start_datetime')), output_field=DurationField()))
            .annotate(days_ago=ExtractDay(F('days_ago_duration')))
        )
    tmp_all = (
        all_points_date
        .values('days_ago')
        .annotate(total=Sum('points_capped'))
        .values('days_ago', 'total')
        .order_by('-days_ago')
    )
    timeseries_all = {}
    for i in tmp_all:
        days_ago = i.pop('days_ago')
        timeseries_all[days_ago] = i

    tmp_user = (
        all_points_date
        .values('days_ago', 'workout__user__id')
        .annotate(total=Sum('points_capped'))
        .order_by('-days_ago')
    )
    timeseries_user = {}
    for i in tmp_user:
        user_id = i.pop('workout__user__id')
        days_ago = i.pop('days_ago')
        if user_id not in timeseries_user:
            timeseries_user[user_id] = {}
        timeseries_user[user_id][days_ago] = i

    # Restrict the team join to this challenge's teams - my_teams spans
    # every competition, so without it a member of another challenge's
    # team leaks that team id (and its points) into this timeseries.
    tmp_team = (
        all_points_date
        .filter(workout__user__my_teams__competition_id=competition)
        .values('days_ago', 'workout__user__my_teams')
        .annotate(total=Sum('points_capped'))
        .order_by('-days_ago')
    )
    timeseries_team = {}
    for i in tmp_team:
        team_id = i.pop('workout__user__my_teams')
        days_ago = i.pop('days_ago')
        if team_id not in timeseries_team:
            timeseries_team[team_id] = {}
        timeseries_team[team_id][days_ago] = i

    # Get user data
    user_dict = {i['id']: i for i in CustomUser.objects.filter(my_competitions=competition).values('id', 'username', 'strava_allow_follow', 'strava_athlete_id', 'profile_picture', 'scaling_kcal', 'scaling_distance').order_by('username', 'id')}
    echo_holds = {}
    if user_dict:
        from drill_instructor.echoes import LIVE_HOLDER_STATUSES
        from drill_instructor.models import LegendEcho
        echo_holds = {
            row["holder_id"]: row["n"]
            for row in (
                LegendEcho.objects.filter(
                    config__competition=competition,
                    holder_id__in=user_dict.keys(),
                    status__in=LIVE_HOLDER_STATUSES,
                )
                .filter(
                    Q(photo_required=False)
                    | (Q(image__isnull=False) & ~Q(image=""))
                )
                .values("holder_id")
                .annotate(n=Count("id"))
            )
        }
    for key, value in user_dict.items():
        if value['strava_allow_follow'] is False:
            value['strava_athlete_id'] = None
        # Profile pictures are not public: expose the authenticated
        # endpoint URL (same-origin relative path is enough - the
        # frontend fetches it with the JWT), never the raw /media/ path.
        value['profile_picture'] = f"/api/user/{value['id']}/picture/" if value['profile_picture'] else None
        value['echoes_held'] = int(echo_holds.get(key, 0))
        try:
            value['scaling_kcal'] = float(value.get('scaling_kcal') or 1)
        except (TypeError, ValueError):
            value['scaling_kcal'] = 1.0
        try:
            value['scaling_distance'] = float(value.get('scaling_distance') or 1)
        except (TypeError, ValueError):
            value['scaling_distance'] = 1.0

    # Public athlete-card extras (no email / legal name). One batch for
    # tags, one for workout counts; streak and active days come from the
    # timeseries we already built.
    tags_by_user = {}
    if user_dict:
        from drill_instructor.game import TAG_CATALOG
        from drill_instructor.models import DogTag
        for tag in DogTag.objects.filter(user_id__in=user_dict.keys()).order_by("earned_at"):
            tags_by_user.setdefault(tag.user_id, []).append({
                "slug": tag.slug,
                "title": TAG_CATALOG.get(tag.slug, {}).get("title", tag.slug),
                "blurb": TAG_CATALOG.get(tag.slug, {}).get("blurb", ""),
            })
    workout_n = {
        row["workout__user__id"]: int(row["n"])
        for row in all_points.values("workout__user__id").annotate(n=Count("workout", distinct=True))
    }
    sport_n = {}
    for row in (
        all_points.exclude(workout__sport_type="Steps")
        .values("workout__user__id", "workout__sport_type")
        .annotate(n=Count("workout", distinct=True))
    ):
        uid = row["workout__user__id"]
        sport = row["workout__sport_type"]
        if uid and sport:
            sport_n.setdefault(uid, {})[sport] = int(row["n"])

    def _day_total(per_day, days_ago):
        cell = per_day.get(days_ago)
        if cell is None:
            cell = per_day.get(str(days_ago))
        return float((cell or {}).get("total") or 0)

    def _streak(per_day):
        start = 0 if _day_total(per_day, 0) > 0 else 1
        if _day_total(per_day, start) <= 0:
            return 0
        n = 0
        d = start
        while _day_total(per_day, d) > 0 and n < 400:
            n += 1
            d += 1
        return n

    # W-L-T is a decoration on the board. A missing duel table (migration
    # not applied yet) or any other OperationalError used to 500 the whole
    # stats payload, and the leaderboard rendered the full-page error box.
    duel_records = {}
    if user_dict:
        from django.db.utils import OperationalError
        try:
            from competition.duels import records_for
            duel_records = records_for(list(user_dict.keys()))
        except OperationalError:
            logger.exception("Duel records unavailable; leaderboard continues without W-L-T")

    for uid, value in user_dict.items():
        days = timeseries_user.get(uid, {})
        value["dog_tags"] = tags_by_user.get(uid, [])
        value["duel_record"] = duel_records.get(uid, {"wins": 0, "losses": 0, "ties": 0})
        value["workouts"] = int(workout_n.get(uid, 0))
        value["active_days"] = sum(1 for d in days if _day_total(days, d) > 0)
        value["streak"] = _streak(days)
        counts = sport_n.get(uid, {})
        value["sports"] = dict(sorted(counts.items(), key=lambda kv: -kv[1])[:4])

    from .skiweek import (
        apply_sambuca_leaderboard,
        apply_sambuca_team_rows,
        apply_sambuca_timeseries,
        sambuca_points_by_user,
    )
    ski_board = sambuca_points_by_user(competition, day_from=day_from, day_to=day_to)
    apply_sambuca_timeseries(ski_board, timeseries_user, timeseries_all, timeseries_team)

    # Get user rankings
    leaderboard_user = list(
        all_points
        .values('workout__user__id')
        .annotate(total_capped=Sum('points_capped'))
        .order_by('-total_capped')
    )
    leaderboard_user = apply_sambuca_leaderboard(ski_board, leaderboard_user, user_dict)
    _stamp_crown_badges(competition_obj, user_dict)
    leaderboard_user = _add_rank(leaderboard_user, key="total_capped", enhance_dict=user_dict, id_field='workout__user__id')

    # "On rank N for X days" streak for every ranked participant.
    days_on_rank = _compute_days_on_rank(competition_obj, timeseries_user, leaderboard_user, user_dict)
    for entry in leaderboard_user:
        entry['days_on_rank'] = days_on_rank.get(entry['id'])

    leaderboard_user_dict = {i['id']: i for i in leaderboard_user}

    # Get team data
    team_dict = {i.id: {'id': i.id, 'name': i.name, 'members': [leaderboard_user_dict.get(i.id, {'id': i.id, 'username': 'ERROR', 'total_capped': None}) for i in i.user.all()]} for i in Team.objects.filter(competition=competition).prefetch_related('user')}
    for key, value in team_dict.items():
        value['active_member_count'] = sum(1 for i in value.get('members', []) if i.get('total_capped', 0) is not None and i.get('total_capped', 0) > 0)
        value['member_count'] = len(value.get('members', []))

    # Get team rankings
    leaderboard_team = (
        all_points
        .values('workout__user__my_teams__id')
        .annotate(total_capped=Sum('points_capped'))
        .order_by('-total_capped')
    )
    folded_teams = apply_sambuca_team_rows(ski_board, leaderboard_team, team_dict)
    if folded_teams is None:
        leaderboard_team = [{**i, 'total_capped': i['total_capped'] / max(1, team_dict[i['workout__user__my_teams__id']]['active_member_count'])} for i in leaderboard_team if i['workout__user__my_teams__id'] in team_dict]
    else:
        leaderboard_team = folded_teams
    leaderboard_team = _add_rank(leaderboard_team, key="total_capped", enhance_dict=team_dict, id_field='workout__user__my_teams__id')
    team_dict = {i['id']: i for i in leaderboard_team}

    # One query for the member ids - not two (values_list + count).
    member_pks = list(competition_obj.user.all().values_list('pk', flat=True))
    competition_details = {
        'name': competition_obj.name,
        'owner': user_dict.get(competition_obj.owner.pk, {'id': competition_obj.owner.pk, 'username': 'ERROR', 'total_capped': None}),
        'members': [user_dict.get(i, {'id': i, 'username': 'ERROR', 'total_capped': None}) for i in member_pks],
        'member_count': len(member_pks),
        'active_member_count': len(timeseries_user),
        'start_date': competition_obj.start_date,
        'start_date_count': (timezone.localdate() - competition_obj.start_date).days,
        'end_date': competition_obj.end_date,
        'end_date_count': (timezone.localdate() - competition_obj.end_date).days,
        'has_teams': competition_obj.has_teams,
        'goals': competition_obj.activitygoal_set.all().values(),
    }

    response_obj = {
        'competition': competition_details,
        'users': user_dict,
        'teams': team_dict,
        'timeseries': {
            'all': timeseries_all,
            'user': timeseries_user,
            'team': timeseries_team,
        },
        'leaderboard': {
            'team': leaderboard_team,
            'individual': leaderboard_user,
        }
    }
    return response_obj


_RANK_GAP_CACHE_TTL = 60 * 60 * 24 * 30
_RANK_GAP_MIN_CHANGE = 5.0
_RANK_GAP_RELATIVE_CHANGE = 0.20


def _rank_gap_state(summary):
    rival = summary.get("rival")
    return {
        "my_rank": summary.get("my_rank"),
        "rival_id": rival.get("id") if rival else None,
        "rival_rank": summary.get("rival_rank"),
        "places_to_rival": summary.get("places_to_rival"),
        "points_to_catch": summary.get("points_to_catch"),
    }


def _rank_gap_changed(previous, current):
    if previous is None:
        return False
    for field in ("my_rank", "rival_id", "rival_rank", "places_to_rival"):
        if previous.get(field) != current.get(field):
            return True
    old_gap = previous.get("points_to_catch")
    new_gap = current.get("points_to_catch")
    if old_gap is None or new_gap is None:
        return old_gap != new_gap
    threshold = max(_RANK_GAP_MIN_CHANGE, abs(float(old_gap)) * _RANK_GAP_RELATIVE_CHANGE)
    return abs(float(new_gap) - float(old_gap)) >= threshold


def _record_rank_gap_change(competition_id, user_id, summary):
    if user_id is None:
        return False
    key = f"home-rank-gap:{competition_id}:{user_id}"
    current = _rank_gap_state(summary)
    previous = cache.get(key)
    changed = _rank_gap_changed(previous, current)
    if previous is None or changed:
        cache.set(key, current, timeout=_RANK_GAP_CACHE_TTL)
    return changed


def get_competition_rank_summary(
    competition_id, user_id, *, track_gap_change=True, pinned_rival_id=None,
):
    """Tiny Home payload: my rank / team rank, not the season snapshot.

    ``track_gap_change=False`` is for post-score coach jobs: they must read
    the current board without consuming Home's separate change indicator.
    """
    Competition = apps.get_model("competition", "Competition")
    Points = apps.get_model("competition", "Points")
    Team = apps.get_model("competition", "Team")
    try:
        comp = Competition.objects.only("start_date", "has_teams").get(pk=competition_id)
    except Competition.DoesNotExist:
        return None
    totals = list(
        Points.objects.filter(
            (Q(award__competition_id=competition_id) | Q(goal__competition_id=competition_id))
            & Q(workout__user__my_competitions__id=competition_id)
        )
        .values("workout__user", "workout__user__username")
        .annotate(total=Sum("points_capped"))
        .order_by("-total")
    )
    from .skiweek import apply_sambuca_rank_rows
    ski_board = apply_sambuca_rank_rows(competition_id, totals)
    my_rank = None
    my_points = 0.0
    my_piste = None
    my_sambuca = None
    my_index = None
    rank = 0
    last = None
    for idx, row in enumerate(totals, start=1):
        if row["total"] != last:
            rank = idx
            last = row["total"]
        if row["workout__user"] == user_id:
            my_rank = rank
            my_points = float(row["total"] or 0)
            my_piste = row.get("piste")
            my_sambuca = row.get("sambuca")
            my_index = idx - 1
            break
    rival = None
    rival_rank = None
    places_to_rival = None
    points_to_catch = None
    rival_is_pinned = False
    if my_index is not None and my_rank is not None:
        pinned_id = None
        if pinned_rival_id is not None:
            try:
                pinned_id = int(pinned_rival_id)
            except (TypeError, ValueError):
                pinned_id = None
        pinned_row = next(
            (row for row in totals if row["workout__user"] == pinned_id and pinned_id != user_id),
            None,
        )
        if pinned_row is not None:
            rival_points = float(pinned_row["total"] or 0)
            rival = {"id": pinned_id, "username": pinned_row["workout__user__username"]}
            rival_rank = 1 + sum(float(row["total"] or 0) > rival_points for row in totals)
            places_to_rival = my_rank - rival_rank
            points_to_catch = rival_points - my_points
            rival_is_pinned = True
        else:
            ahead = [row for row in totals[:my_index] if float(row["total"] or 0) > my_points]
            if ahead:
                nearest = min(ahead, key=lambda row: float(row["total"] or 0))
                nearest_points = float(nearest["total"] or 0)
                rival = {
                    "id": nearest["workout__user"],
                    "username": nearest["workout__user__username"],
                }
                rival_rank = 1 + sum(float(row["total"] or 0) > nearest_points for row in totals)
                places_to_rival = my_rank - rival_rank
                points_to_catch = nearest_points - my_points
    team_rank = None
    if comp.has_teams:
        team = Team.objects.filter(competition_id=competition_id, user__id=user_id).first()
        if team is not None:
            team_totals = []
            for t in Team.objects.filter(competition_id=competition_id).prefetch_related("user"):
                member_ids = {u.id for u in t.user.all()}
                pts = sum(float(r["total"] or 0) for r in totals if r["workout__user"] in member_ids)
                active = sum(1 for r in totals if r["workout__user"] in member_ids and (r["total"] or 0) > 0)
                team_totals.append((t.id, pts / max(1, active)))
            team_totals.sort(key=lambda x: -x[1])
            tr = 0
            last_v = None
            for idx, (tid, val) in enumerate(team_totals, start=1):
                if val != last_v:
                    tr = idx
                    last_v = val
                if tid == team.id:
                    team_rank = tr
                    break
    start_count = (timezone.localdate() - comp.start_date).days
    summary = {
        "my_rank": my_rank,
        "my_points": my_points,
        "rival": rival,
        "rival_is_pinned": rival_is_pinned,
        "rival_rank": rival_rank,
        "places_to_rival": places_to_rival,
        "points_to_catch": points_to_catch,
        "team_rank": team_rank,
        "started": start_count >= 0,
        "start_date_count": start_count,
        "has_teams": comp.has_teams,
    }
    if ski_board is not None:
        summary["my_piste_points"] = round(float(my_piste or 0), 2)
        summary["my_sambuca_points"] = round(float(my_sambuca or 0), 2)
        summary["points_breakdown"] = [
            {"label": "Piste", "kind": "piste", "points": summary["my_piste_points"]},
            {"label": "Sambuca", "kind": "sambuca", "points": summary["my_sambuca_points"]},
        ]
    summary["gap_changed"] = (
        _record_rank_gap_change(competition_id, user_id, summary)
        if track_gap_change else False
    )
    return summary
