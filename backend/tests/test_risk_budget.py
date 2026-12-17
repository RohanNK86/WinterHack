"""The Winter Risk Budget table from docs/BLUEPRINT_v2.md, as assertions.

The headline claim: a normal walk on his usual route never alerts, whatever the weather.
"""

import pytest

from raasta.risk import (
    ASK_PAPA_AT,
    ESCALATE_AT,
    NUDGE_AT,
    Action,
    Conditions,
    WalkState,
    action_for,
    drain_per_min,
    minutes_until,
    step,
    weather_multiplier,
)

MILD_DAY = Conditions(minutes_to_sunset=180, temp_c=18, visibility_m=5000)
COLD_NIGHT = Conditions(minutes_to_sunset=-20, temp_c=7, visibility_m=2000)
COLD_FOG_NIGHT = Conditions(minutes_to_sunset=-20, temp_c=7, visibility_m=300)


def on_route(elapsed=20, usual=40):
    return WalkState(inside_corridor=True, elapsed_min=elapsed, usual_duration_min=usual)


def off_route(elapsed=20, usual=40):
    return WalkState(inside_corridor=False, elapsed_min=elapsed, usual_duration_min=usual)


@pytest.mark.parametrize("cond", [MILD_DAY, COLD_NIGHT, COLD_FOG_NIGHT])
def test_usual_route_on_time_never_drains_in_any_weather(cond):
    assert drain_per_min(on_route(), cond) == 0
    assert minutes_until(ESCALATE_AT, on_route(), cond) is None


def test_papas_real_december_evening_walk_never_alerts():
    """5:00 PM walk, usual 40 min, sunset 5:20, 7°C, 800 m visibility; he is home by 5:45."""
    budget = 100.0
    for minute in range(0, 45):
        cond = Conditions(minutes_to_sunset=20 - minute, temp_c=7, visibility_m=800)
        budget = step(budget, on_route(elapsed=minute), cond, 1)
    assert budget == 100.0
    assert action_for(budget) is Action.NONE


def test_weather_multiplier_is_capped_at_3():
    assert weather_multiplier(COLD_FOG_NIGHT) == 3.0
    assert weather_multiplier(COLD_NIGHT) == pytest.approx(1.8 * 1.5)


def test_off_route_mild_daylight():
    w = off_route()
    assert drain_per_min(w, MILD_DAY) == 6
    assert minutes_until(NUDGE_AT, w, MILD_DAY) == pytest.approx(10.0)
    assert minutes_until(ASK_PAPA_AT, w, MILD_DAY) == pytest.approx(13.33, abs=0.01)
    assert minutes_until(ESCALATE_AT, w, MILD_DAY) == pytest.approx(16.67, abs=0.01)


def test_overdue_on_usual_route_after_sunset_cold():
    w = on_route(elapsed=60, usual=40)  # 20 min past usual, 10 past grace
    assert drain_per_min(w, COLD_NIGHT) == pytest.approx(5.4)
    assert minutes_until(ASK_PAPA_AT, w, COLD_NIGHT) == pytest.approx(14.81, abs=0.01)
    assert minutes_until(ESCALATE_AT, w, COLD_NIGHT) == pytest.approx(18.52, abs=0.01)


def test_off_route_after_sunset_cold_fog_is_fast():
    w = off_route()
    assert drain_per_min(w, COLD_FOG_NIGHT) == 18
    assert minutes_until(ASK_PAPA_AT, w, COLD_FOG_NIGHT) == pytest.approx(4.44, abs=0.01)
    assert minutes_until(ESCALATE_AT, w, COLD_FOG_NIGHT) == pytest.approx(5.56, abs=0.01)


def test_signal_lost_counts_as_off_route():
    w = WalkState(inside_corridor=True, elapsed_min=10, usual_duration_min=40, minutes_since_last_ping=6)
    assert drain_per_min(w, MILD_DAY) == 6


def test_grace_period_boundary():
    assert drain_per_min(on_route(elapsed=50, usual=40), MILD_DAY) == 0
    assert drain_per_min(on_route(elapsed=50.1, usual=40), MILD_DAY) == 2


@pytest.mark.parametrize(
    "budget,expected",
    [(100, Action.NONE), (41, Action.NONE), (40, Action.NUDGE), (21, Action.NUDGE),
     (20, Action.ASK_PAPA), (0.1, Action.ASK_PAPA), (0, Action.ESCALATE)],
)
def test_thresholds(budget, expected):
    assert action_for(budget) is expected


def test_budget_never_goes_negative():
    assert step(5, off_route(), COLD_FOG_NIGHT, 60) == 0
