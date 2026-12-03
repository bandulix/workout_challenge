"""Shared one-liners for a workout (feed payload and LLM prompts)."""


def format_workout_summary(workout, *, downhill=False):
    """Return ``(summary, duration_min)``. ``duration_min`` is None when
    the workout has no duration. Empty workout → ``("", None)``.

    ``downhill`` is set for a ski-week feed so a ski sport's kilometres
    are the downhill figure. Other challenges keep the session total.
    """
    if workout is None:
        return "", None
    parts = []
    duration_min = None
    if workout.duration is not None:
        duration_min = round(workout.duration.total_seconds() / 60)
        parts.append(f"{duration_min} min {workout.sport_type}")
    else:
        parts.append(workout.sport_type)
    from workouts.ski_distance import SKI_SPORTS, downhill_km
    if downhill and getattr(workout, "sport_type", None) in SKI_SPORTS:
        km = downhill_km(workout)
        if km:
            parts.append(f"{km:.2f} km")
    elif workout.distance is not None and workout.sport_type != "Steps":
        parts.append(f"{float(workout.distance):.2f} km")
    if workout.kcal is not None:
        parts.append(f"{round(float(workout.kcal))} kcal")
    elevation = getattr(workout, "elevation_m", None)
    if elevation is not None:
        parts.append(f"{round(float(elevation))} hm")
    runs = getattr(workout, "runs", None)
    if runs is not None:
        parts.append(f"{int(runs)} runs")
    return " · ".join(parts), duration_min
