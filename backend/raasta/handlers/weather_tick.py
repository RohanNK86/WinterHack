"""EventBridge Scheduler, every 5 min (owner: Chaithanya).

Writes PROFILE.weather from Open-Meteo, and once a day, 15 min before Papa's usual walk, sends the
pre-walk wrist nudge ("5:20 pe andhera ho jayega. Shawl pehen lijiye, 7° hai. Phone charge kar lijiye.").
Only for the real elder: papa-demo runs on simulated time, so live weather would be wrong for it.
"""

import logging
from datetime import UTC, datetime, time, timedelta

from raasta import push, store, weather
from raasta.memory import IST

log = logging.getLogger("raasta.weather_tick")

ELDER = "papa"
NUDGE_BEFORE = timedelta(minutes=15)
DEFAULT_WALK_START = "17:00"


def handler(event, context):
    tick(ELDER, datetime.now(UTC))


def tick(elder_id: str, now: datetime) -> None:
    profile = store.get_profile(elder_id)
    if not profile:
        log.warning("No profile for %s yet (seed not run)", elder_id)
        return
    current = weather.fetch(profile["home_lat"], profile["home_lon"], now)
    store.update_profile(elder_id, weather=current)
    _prewalk_nudge(elder_id, profile, current, now.astimezone(IST))


def _prewalk_nudge(elder_id: str, profile: dict, current: dict, now: datetime) -> None:
    start_at = time.fromisoformat(profile.get("usual_walk_start_local", DEFAULT_WALK_START))
    walk_start = datetime.combine(now.date(), start_at, tzinfo=IST)
    today = now.date().isoformat()
    if not walk_start - NUDGE_BEFORE <= now < walk_start:
        return
    if profile.get("prewalk_nudge_date") == today or not profile.get("inside_home", True):
        return
    text = weather.prewalk_text(current, profile.get("battery_pct"), walk_start, float(profile.get("usual_walk_min", 35)))
    if not text:
        return
    try:
        push.wrist_nudge(elder_id, text)
    except push.PushError as e:   # the next tick tries again until the walk starts
        log.error("Pre-walk nudge failed: %s", e)
        store.update_profile(elder_id, last_delivery_error="prewalk_nudge: PushError")
        return
    store.update_profile(elder_id, prewalk_nudge_date=today)
