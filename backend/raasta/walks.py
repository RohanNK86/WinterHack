"""Evening walk metrics. Pattern names follow Martino-Saltzman et al. (PMID 1778493).

The thresholds classify GPS traces for this app. They carry no clinical interpretation.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from statistics import median
from typing import Callable

from raasta.memory import IST
from raasta.sim import distance_m

MAX_ACCURACY_M = 50  # Drop fixes whose reported uncertainty exceeds 50 m.
USUAL_CORRIDOR_FRACTION = 0.8  # Include only comparable routes in loop-time medians.
DIRECT_CORRIDOR_FRACTION = 0.9  # Direct walks stay in the corridor for at least 90% of fixes.
STOP_RADIUS_M = 15  # All fixes in a candidate stop must stay within 15 m of its first fix.
STOP_MIN_SECONDS = 60  # A candidate lasts at least a minute.
STOP_MAX_GAP_SECONDS = 120  # A gap of more than two minutes breaks evidence of a continuous stop.
HOME_RADIUS_M = 60  # Count stops only outside the home zone.
MIN_HEADING_STEP_M = 8  # Ignore smaller movements when counting heading reversals.
REVERSAL_DEGREES = 150  # A turn greater than 150 degrees counts as a reversal.
PACING_REVERSALS = 3  # At least three reversals within the same small area indicate pacing.
PACING_RADIUS_M = 100  # Pacing stays within 100 m of its starting point.
LAP_CELL_M = 30  # Use a local 30 m grid to find repeated circuits.
LAP_MIN_SECONDS = 180  # A circuit must take at least three minutes.
LAP_MIN_CELLS = 4  # A circuit must span at least four cells, including the starting cell.
LAP_RETURNS = 2  # Two separated returns to one cell are needed to call it lapping.
PATTERNS = ("direct", "pacing", "lapping", "random")
BASELINE_WEEKS = 3
MIN_COMPARABLE_LOOPS = 3
LOOP_INCREASE_PERCENT = 15
DISCLAIMER = "A pattern to show his doctor, not a diagnosis."


def _time(value: str | datetime) -> datetime:
    at = datetime.fromisoformat(value) if isinstance(value, str) else value
    return at.replace(tzinfo=UTC) if at.tzinfo is None else at


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return distance_m(*a, *b)


def _stops(track, home, sunset):
    stops = []
    i = 0
    while i < len(track):
        start, point = track[i]
        if _distance(point, home) <= HOME_RADIUS_M:
            i += 1
            continue
        j = i + 1
        while j < len(track):
            at, fix = track[j]
            if (
                (at - track[j - 1][0]).total_seconds() > STOP_MAX_GAP_SECONDS
                or _distance(fix, point) > STOP_RADIUS_M
                or _distance(fix, home) <= HOME_RADIUS_M
            ):
                break
            j += 1
        duration = (track[j - 1][0] - start).total_seconds()
        if duration >= STOP_MIN_SECONDS:
            stops.append({
                "start_at": start.isoformat(timespec="seconds"),
                "duration_s": round(duration),
                "minutes_from_sunset": (start - sunset).total_seconds() / 60 if sunset else None,
                "lat": round(point[0], 3),
                "lon": round(point[1], 3),
            })
            i = j
        else:
            i += 1
    return stops


def _lap_count(track, origin):
    lat0, lon0 = origin
    metres_per_lon = 111_320 * math.cos(math.radians(lat0))
    visits = []
    anchors = {}
    completed = Counter()
    for at, (lat, lon) in track:
        cell = (
            math.floor((lat - lat0) * 111_320 / LAP_CELL_M + 0.5),
            math.floor((lon - lon0) * metres_per_lon / LAP_CELL_M + 0.5),
        )
        if visits and cell == visits[-1]:
            continue
        since, index = anchors.setdefault(cell, (at, len(visits)))
        if (at - since).total_seconds() >= LAP_MIN_SECONDS and len(set(visits[index:])) >= LAP_MIN_CELLS:
            completed[cell] += 1
            if completed[cell] >= LAP_RETURNS:
                return completed[cell]
            anchors[cell] = (at, len(visits))
        visits.append(cell)
    return max(completed.values(), default=0)


def _classify(track, corridor_fraction, max_from_start):
    previous = track[0][1]
    heading = None
    reversals = 0
    for _, point in track[1:]:
        if _distance(previous, point) < MIN_HEADING_STEP_M:
            continue
        dx = (point[1] - previous[1]) * math.cos(math.radians(previous[0]))
        bearing = math.degrees(math.atan2(dx, point[0] - previous[0]))
        if heading is not None and abs((bearing - heading + 180) % 360 - 180) > REVERSAL_DEGREES:
            reversals += 1
        previous, heading = point, bearing
    if reversals >= PACING_REVERSALS and max_from_start <= PACING_RADIUS_M:
        return "pacing"
    if _lap_count(track, track[0][1]) >= LAP_RETURNS:
        return "lapping"
    if corridor_fraction >= DIRECT_CORRIDOR_FRACTION and reversals < PACING_REVERSALS:
        return "direct"
    return "random"


def summarize_walk(
    pings: list[dict], home: tuple[float, float], is_in_corridor: Callable[[float, float], bool],
    sunset: str | datetime | None,
) -> dict | None:
    """Summarize ISO-timestamped fixes. Home and the corridor callable use (lat, lon)."""
    track = sorted(
        (_time(p["at"]), (float(p["lat"]), float(p["lon"])))
        for p in pings if p.get("acc") is None or float(p["acc"]) <= MAX_ACCURACY_M
    )
    if len(track) < 2 or track[0][0] == track[-1][0]:
        return None
    duration = (track[-1][0] - track[0][0]).total_seconds() / 60
    distance = sum(_distance(a[1], b[1]) for a, b in zip(track, track[1:]))
    corridor_fraction = sum(is_in_corridor(*point) for _, point in track) / len(track)
    return {
        "duration_min": round(duration, 2),
        "distance_m": round(distance, 1),
        "speed_m_per_min": round(distance / duration, 2),
        "corridor_fraction": corridor_fraction,
        "is_usual_loop": corridor_fraction >= USUAL_CORRIDOR_FRACTION,
        "stops": _stops(track, home, _time(sunset) if sunset else None),
        "max_distance_from_home_m": round(max(_distance(point, home) for _, point in track), 1),
        "path_pattern": _classify(track, corridor_fraction, max(_distance(point, track[0][1]) for _, point in track)),
    }


def _stops_in(rows):
    return [stop for row in rows for stop in row["stops"]]


def _week_summary(rows, start):
    loops = [float(row["duration_min"]) for row in rows if row["is_usual_loop"]]
    stops = _stops_in(rows)
    patterns = Counter(row["path_pattern"] for row in rows)
    return {
        "week_start": start.isoformat(),
        "walks": len(rows),
        "usual_loops": len(loops),
        "median_loop_min": median(loops) if loops else None,
        "median_speed_m_per_min": median(float(row["speed_m_per_min"]) for row in rows) if rows else None,
        "stops_total": len(stops),
        "stops_after_sunset": sum(s["minutes_from_sunset"] is not None and s["minutes_from_sunset"] >= 0 for s in stops),
        "max_distance_from_home_m": max((float(row["max_distance_from_home_m"]) for row in rows), default=None),
        "patterns": {name: patterns[name] for name in PATTERNS},
    }


def _weeks_by_start(rows, latest_week_start, weeks):
    first = latest_week_start - timedelta(weeks=weeks - 1)
    grouped = defaultdict(list)
    for row in rows:
        local_day = _time(row["SK"].removeprefix("WALK#")).astimezone(IST).date()
        offset = (local_day - first).days // 7
        if 0 <= offset < weeks:
            grouped[first + timedelta(weeks=offset)].append(row)
    return [(day, grouped[day]) for day in (first + timedelta(weeks=i) for i in range(weeks))]


def trend_flags(weeks: list[dict]) -> list[str]:
    """Compare the latest week with the median of the previous three comparable weeks."""
    comparison = weeks[-(BASELINE_WEEKS + 1):]
    if len(comparison) <= BASELINE_WEEKS or any(w["usual_loops"] < MIN_COMPARABLE_LOOPS for w in comparison):
        return []
    *previous, latest = comparison
    flags = []
    baseline = median(w["median_loop_min"] for w in previous)
    if baseline:
        change = (latest["median_loop_min"] / baseline - 1) * 100
        if change >= LOOP_INCREASE_PERCENT or math.isclose(change, LOOP_INCREASE_PERCENT):
            flags.append(f"Loop time {change:.0f}% longer than his previous {BASELINE_WEEKS} weeks.")
    earlier_stops = median(w["stops_total"] for w in previous)
    if latest["stops_total"] >= max(3, 2 * earlier_stops):
        flags.append(f"Stops rose to {latest['stops_total']} this week from a median of {earlier_stops:g} in his previous {BASELINE_WEEKS} weeks.")
    return flags


def build_report(elder_id: str, rows: list[dict], latest_week_start: date, weeks: int = 4) -> dict:
    """Group walks by start date in IST and return the requested window, oldest first."""
    groups = _weeks_by_start(rows, latest_week_start, max(BASELINE_WEEKS + 1, weeks))
    summaries = [_week_summary(group, start) for start, group in groups]
    recent = sorted(_stops_in(groups[-1][1]), key=lambda stop: _time(stop["start_at"]), reverse=True)[:5]
    return {
        "elder_id": elder_id,
        "weeks": summaries[-weeks:],
        "recent_stops": [
            {
                "start_at": s["start_at"], "duration_s": int(s["duration_s"]),
                "minutes_from_sunset": float(s["minutes_from_sunset"]) if s["minutes_from_sunset"] is not None else None,
                "lat": round(float(s["lat"]), 3), "lon": round(float(s["lon"]), 3),
            }
            for s in recent
        ],
        "flags": trend_flags(summaries),
        "has_seeded_data": any(row.get("seeded", False) for _, group in groups for row in group),
        "disclaimer": DISCLAIMER,
    }


def record_walk(elder_id: str, started_at: str | None, ended_at: str) -> None:
    """Store an observed walk after its return has been saved. Only this adapter performs I/O."""
    import os

    import boto3
    from botocore.config import Config

    from raasta import store
    from raasta.sim import in_polygon

    if not started_at or _time(started_at) >= _time(ended_at):
        return
    pings = store.get_walk_pings(elder_id, started_at, ended_at)
    if len(pings) < 2:
        return
    profile = store.get_profile(elder_id)
    if not profile:
        return
    fence = boto3.client("location", config=Config(connect_timeout=2, read_timeout=2, retries={"max_attempts": 0}))
    polygon = fence.get_geofence(
        CollectionName=os.environ["GEOFENCE_COLLECTION"],
        GeofenceId=profile.get("corridor_geofence_id") or f"{elder_id}-corridor",
    )["Geometry"]["Polygon"]

    def inside(lat, lon):
        return in_polygon(lon, lat, polygon[0]) and not any(in_polygon(lon, lat, hole) for hole in polygon[1:])

    sunset = (profile.get("weather") or {}).get("sunset_utc")
    if sunset and _time(sunset).astimezone(IST).date() != _time(started_at).astimezone(IST).date():
        sunset = None
    home = (float(profile["home_lat"]), float(profile["home_lon"]))
    summary = summarize_walk(pings, home, inside, sunset)
    if summary is not None:
        if elder_id == "papa-demo":
            summary["seeded"] = True
        store.put_walk(elder_id, started_at, summary)
