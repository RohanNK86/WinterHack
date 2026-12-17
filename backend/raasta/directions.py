"""What to tell Papa about getting home: where he is, how far home is, and what to do now. Owner: Chaithanya.

No left or right: GPS does not know which way he is facing, so a turn could send him the wrong way.
Responders get the full route on the map. Callers must be authorized for GetDirectionsHome first
(saathi.directions_home does that).
"""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime

import boto3
from botocore.config import Config

from raasta import store

log = logging.getLogger("raasta.directions")

STAY = "Jahan hain wahin ruk jaiye, kisi dukaan ke paas."
SAFE = f"Papa, {STAY[0].lower()}{STAY[1:]}"
_FRESH_S = 300
_AWS = Config(connect_timeout=2, read_timeout=3, retries={"total_max_attempts": 1})


def _distance(km: float) -> str:
    metres = max(50, round(km * 1000 / 50) * 50)
    return f"{metres} metre" if metres < 1000 else f"{metres / 1000:.1f} kilometre"


def _stale(elder_id: str, profile: dict) -> bool:
    if elder_id == "papa-demo":   # runs on simulated time
        return False
    last = profile.get("last_ping_at")
    return not last or (datetime.now(UTC) - datetime.fromisoformat(last)).total_seconds() > _FRESH_S


def place_name(profile: dict) -> str | None:
    """Short name of where he is, such as "Aminabad Market". None if unknown."""
    client = boto3.client("location", config=_AWS)
    results = client.search_place_index_for_position(
        IndexName=os.environ["PLACE_INDEX"],
        Position=[float(profile["last_lon"]), float(profile["last_lat"])],
        MaxResults=1,
    )["Results"]
    parts = [p.strip() for p in results[0]["Place"]["Label"].split(",")] if results else []
    return next((p for p in parts if p and not p[0].isdigit()), None)


def _km_home(profile: dict) -> float:
    return boto3.client("location", config=_AWS).calculate_route(
        CalculatorName=os.environ["ROUTE_CALCULATOR"],
        DeparturePosition=[float(profile["last_lon"]), float(profile["last_lat"])],
        DestinationPosition=[float(profile["home_lon"]), float(profile["home_lat"])],
        TravelMode="Walking",
        DistanceUnit="Kilometers",
    )["Summary"]["Distance"]


def home_text(elder_id: str) -> str:
    """Never raises: if his position is old or Location Service fails, the advice is simply to stay put."""
    profile = store.get_profile(elder_id) or {}
    if profile.get("inside_home"):
        return "Papa, aap ghar par hi hain."
    if profile.get("last_lat") is None or _stale(elder_id, profile):
        return SAFE
    try:
        place, km = place_name(profile), _km_home(profile)
    except Exception:
        log.exception("Location Service failed; telling Papa to stay where he is")
        return SAFE
    where = f"Papa, aap {place} ke paas hain. " if place else "Papa, "
    usual_walk = profile.get("inside_corridor", True) and not profile.get("active_incident_id")
    advice = "Apne roz ke raaste par chalte rahiye." if usual_walk else STAY
    return f"{where}Ghar yahan se {_distance(km)} door hai. {advice}"
