"""When does Papa ask the same things? Questions timed against sunset, for his doctor. Owner: Chaithanya.

Every number and suggestion here comes from code. Shape: contracts/mocks/sundowning_report.json.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from raasta import store
from raasta.memory import IST

BUCKETS = ((-120, -60), (-60, 0), (0, 40), (40, 120))   # minutes from sunset, start included, end not
DISCLAIMER = "A pattern to show his doctor, not a diagnosis."
_PEAK_MIN = 45
_STEP_MIN = 15
_MIN_FOR_SUGGESTIONS = 5


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _asked_at(row: dict) -> datetime:
    return datetime.fromisoformat(row["SK"].removeprefix("Q#")).astimezone(IST)


def _clock(minute_of_day: int) -> str:
    return f"{minute_of_day // 60:02}:{minute_of_day % 60:02}"


def _minute_of_day(at: datetime) -> int:
    return at.hour * 60 + at.minute


def _top_questions(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        # "other" is a mix of unrelated questions, so only identical ones count as repeats.
        words = " ".join(row["question_text"].casefold().split()) if row["topic"] == "other" else ""
        groups[row["topic"], words].append(row["question_text"])
    ranked = sorted(groups.items(), key=lambda g: -len(g[1]))[:5]
    return [
        {"topic": topic, "example": Counter(texts).most_common(1)[0][0], "count": len(texts)}
        for (topic, _), texts in ranked
    ]


def _peak_start(rows: list[dict]) -> int | None:
    """Start of the 45 minutes of the day with the most questions, in minutes since midnight."""
    if not rows:
        return None
    minutes = [_minute_of_day(_asked_at(r)) for r in rows]
    starts = range(0, 24 * 60 - _PEAK_MIN + 1, _STEP_MIN)
    return max(starts, key=lambda s: sum(s <= m < s + _PEAK_MIN for m in minutes))


def _suggestions(elder_id: str, total: int, buckets: list[dict], top: list[dict], peak: int | None) -> list[str]:
    near_sunset = sum(b["count"] for b in buckets if not b["bucket"].startswith("-120"))
    if total < _MIN_FOR_SUGGESTIONS or near_sunset * 2 < total:
        return []
    profile = store.get_profile(elder_id) or {}
    sunset_utc = (profile.get("weather") or {}).get("sunset_utc")
    tips = []
    if sunset_utc:
        sunset = _minute_of_day(datetime.fromisoformat(sunset_utc).astimezone(IST))
        leave = (sunset - int(profile.get("usual_walk_min", 35)) - 30) // 15 * 15
        tips = [
            f"Start the walk at {_clock(leave)} so he is home before sunset ({_clock(sunset)}).",
            f"Lights on at {_clock((sunset - 10) // 5 * 5)}.",
        ]
    if top[0]["topic"] == "family_visit":
        child = next((r["name"] for r in store.get_responders(elder_id) if r["role"] in ("daughter", "son")), "family")
        tips.append(f"A call from {child} around {_clock(peak + 15)} may reduce repeat questions.")
    return tips


def report(elder_id: str, start: date) -> dict:
    """Seven days of questions from `start` (Indian dates)."""
    end = start + timedelta(days=7)
    rows = [r for r in store.get_questions(elder_id) if start <= _asked_at(r).date() < end]
    from_sunset = [int(r["minutes_from_sunset"]) for r in rows if r.get("minutes_from_sunset") is not None]
    buckets = [{"bucket": f"{lo}..{hi}", "count": sum(lo <= m < hi for m in from_sunset)} for lo, hi in BUCKETS]
    top = _top_questions(rows)
    peak = _peak_start(rows)
    return {
        "elder_id": elder_id,
        "week_start": start.isoformat(),
        "total_questions": len(rows),
        "top_questions": top,
        "by_minutes_from_sunset": buckets,
        "peak_window_local": None if peak is None else f"{_clock(peak)}-{_clock(peak + _PEAK_MIN)}",
        "suggestions": _suggestions(elder_id, len(rows), buckets, top, peak),
        "disclaimer": DISCLAIMER,
    }
