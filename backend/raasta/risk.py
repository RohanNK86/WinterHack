"""Winter Risk Budget: deterministic, no model involved.

Papa starts each walk with B = 100. The budget drains only when something is
unusual: he is off his usual route, overdue, or his phone has gone silent.
Sunset, cold and fog make an unusual situation drain faster, but the combined
weather multiplier is capped at 3x so a cold foggy evening alone never alerts.

Thresholds:  B <= 40 -> NUDGE (wrist notification)
             B <= 20 -> ASK_PAPA (call that rings on his watch)
             B <= 0  -> ESCALATE (Step Functions family ladder)

Every number here is asserted in tests/test_risk_budget.py. Change a number,
update the table in docs/BLUEPRINT_v2.md and the test together.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

START_BUDGET = 100.0
GRACE_MIN = 10.0            # minutes past his usual walk length before "overdue"
DRAIN_OVERDUE = 2.0         # pts/min, inside his usual route but overdue
DRAIN_OFF_ROUTE = 6.0       # pts/min, outside the route corridor (or signal lost)
WEATHER_CAP = 3.0
SIGNAL_LOST_AFTER_MIN = 5.0  # no GPS ping for this long while out = treat as off-route

NUDGE_AT = 40.0
ASK_PAPA_AT = 20.0
ESCALATE_AT = 0.0


class Action(str, Enum):
    NONE = "NONE"
    NUDGE = "NUDGE"
    ASK_PAPA = "ASK_PAPA"
    ESCALATE = "ESCALATE"


@dataclass(frozen=True)
class Conditions:
    """Weather and light, refreshed by the weather_tick Lambda every 5 minutes."""

    minutes_to_sunset: float  # negative once the sun has set
    temp_c: float
    visibility_m: float


@dataclass(frozen=True)
class WalkState:
    inside_corridor: bool       # from Location Service geofence ENTER/EXIT events
    elapsed_min: float          # since he left the Home geofence
    usual_duration_min: float   # learned or set by family
    minutes_since_last_ping: float = 0.0


def light_multiplier(minutes_to_sunset: float) -> float:
    if minutes_to_sunset > 15:
        return 1.0
    if minutes_to_sunset > 0:
        return 1.3
    return 1.8


def temp_multiplier(temp_c: float) -> float:
    if temp_c > 15:
        return 1.0
    if temp_c >= 10:
        return 1.2
    return 1.5


def fog_multiplier(visibility_m: float) -> float:
    if visibility_m > 1000:
        return 1.0
    if visibility_m >= 400:
        return 1.2
    return 1.5


def weather_multiplier(c: Conditions) -> float:
    m = light_multiplier(c.minutes_to_sunset) * temp_multiplier(c.temp_c) * fog_multiplier(c.visibility_m)
    return min(WEATHER_CAP, m)


def route_drain(w: WalkState) -> float:
    if w.minutes_since_last_ping >= SIGNAL_LOST_AFTER_MIN:
        return DRAIN_OFF_ROUTE
    if not w.inside_corridor:
        return DRAIN_OFF_ROUTE
    if w.elapsed_min <= w.usual_duration_min + GRACE_MIN:
        return 0.0
    return DRAIN_OVERDUE


def drain_per_min(w: WalkState, c: Conditions) -> float:
    return route_drain(w) * weather_multiplier(c)


def step(budget: float, w: WalkState, c: Conditions, minutes: float) -> float:
    """Advance the budget by `minutes` under constant walk state and conditions."""
    return max(0.0, min(START_BUDGET, budget - drain_per_min(w, c) * minutes))


def action_for(budget: float) -> Action:
    if budget <= ESCALATE_AT:
        return Action.ESCALATE
    if budget <= ASK_PAPA_AT:
        return Action.ASK_PAPA
    if budget <= NUDGE_AT:
        return Action.NUDGE
    return Action.NONE


def minutes_until(threshold: float, w: WalkState, c: Conditions, budget: float = START_BUDGET) -> float | None:
    """Minutes of constant conditions until the budget reaches `threshold`; None if it never drains."""
    rate = drain_per_min(w, c)
    if rate <= 0:
        return None
    return max(0.0, (budget - threshold) / rate)
