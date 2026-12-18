"""Shared GPS ingestion; the public simulator is always isolated to papa-demo."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import math
import os
from datetime import UTC, datetime
from functools import lru_cache

import boto3
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from raasta import push, risk, store

log = logging.getLogger(__name__)


class Ping(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    tst: float = Field(gt=0, le=253402300799)
    acc: float = Field(default=0, ge=0)
    batt: int | None = Field(default=None, ge=0, le=100)


@lru_cache(maxsize=1)
def runtime_secret():
    return json.loads(
        boto3.client("secretsmanager").get_secret_value(SecretId=os.environ.get("SECRETS_ID", "raasta/runtime"))[
            "SecretString"
        ]
    )


def device_auth(header):
    try:
        scheme, encoded = header.split(" ", 1)
        username, password = base64.b64decode(encoded, validate=True).decode().split(":", 1)
        key = runtime_secret()["device_key"]
        if scheme.lower() == "basic" and username == "papa" and key and hmac.compare_digest(password, key):
            return
    except (ValueError, UnicodeError, KeyError, AttributeError):
        pass
    raise HTTPException(
        401,
        detail={"error": "UNAUTHORIZED", "reason": "Invalid device credentials"},
        headers={"WWW-Authenticate": "Basic"},
    )


def timestamp(value):
    if isinstance(value, (int, float)):
        return float(value)
    return datetime.fromisoformat(str(value)).timestamp()


def iso(value):
    return datetime.fromtimestamp(value, UTC).isoformat(timespec="seconds")


def distance_m(lat1, lon1, lat2, lon2):
    a, b = math.radians(float(lat1)), math.radians(float(lat2))
    dlat, dlon = b - a, math.radians(float(lon2) - float(lon1))
    h = math.sin(dlat / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(dlon / 2) ** 2
    return 6371000 * 2 * math.asin(min(1, math.sqrt(h)))


def in_polygon(lon, lat, ring):
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def geofence_membership(elder_id, lat, lon):
    """Read AWS polygons, rather than accepting an inside-home claim from the caller."""
    client = boto3.client("location")
    result = {}
    for kind in ("home", "corridor"):
        fence = client.get_geofence(CollectionName=os.environ["GEOFENCE_COLLECTION"], GeofenceId=f"{elder_id}-{kind}")
        rings = fence["Geometry"]["Polygon"]
        result[kind] = in_polygon(lon, lat, rings[0]) and not any(in_polygon(lon, lat, r) for r in rings[1:])
    return result


def emit(kind, detail):
    result = boto3.client("events").put_events(
        Entries=[
            {
                "Source": "raasta",
                "DetailType": kind,
                "EventBusName": os.environ.get("EVENT_BUS", "raasta"),
                "Detail": json.dumps(detail),
            }
        ]
    )
    if result.get("FailedEntryCount"):
        raise RuntimeError(f"Event publication failed: {result['Entries']}")


def ingest(elder_id, ping: Ping):
    from botocore.exceptions import ClientError

    try:
        with store.elder_lock(elder_id):
            return _ingest(elder_id, ping)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(409, detail={"error": "STATE_BUSY", "reason": "Retry this GPS sample shortly"}) from exc
        raise


def _ingest(elder_id, ping):
    from raasta.handlers import geofence_event

    profile = store.get_profile(elder_id)
    if not profile:
        raise HTTPException(404, detail={"error": "NOT_SEEDED", "reason": "Elder profile is missing"})
    at = iso(ping.tst)
    previous = timestamp(profile["last_ping_at"]) if profile.get("last_ping_at") else ping.tst
    if ping.tst <= previous and profile.get("last_ping_at"):
        return result(elder_id, profile, 0)
    # Walk Papa advances 30 simulated seconds per replay point. Location rejects
    # future SampleTime values, so its demo tracker uses receipt time while the
    # risk engine and home debounce below retain the simulated walk clock.
    # Real phone samples must retain the device's original measurement time.
    sample_time = datetime.fromtimestamp(ping.tst, UTC)
    if elder_id == "papa-demo":
        sample_time = min(sample_time, datetime.now(UTC))
    response = boto3.client("location").batch_update_device_position(
        TrackerName=os.environ["TRACKER_NAME"],
        Updates=[
            {
                "DeviceId": elder_id,
                "Position": [ping.lon, ping.lat],
                "SampleTime": sample_time,
                "Accuracy": {"Horizontal": ping.acc},
            }
        ],
    )
    if response.get("Errors"):
        # Keep the provider's reason in the logs (no coordinates) so a failed sample can be diagnosed.
        log.error("Location position update rejected for %s: %s", elder_id,
                  [e.get("Error") for e in response["Errors"]])
        raise HTTPException(502, detail={"error": "LOCATION_FAILED", "reason": "Position update failed"})
    membership = geofence_membership(elder_id, ping.lat, ping.lon)
    # The simulator uses the very same AWS polygon evidence as the phone.
    for kind in ("home", "corridor"):
        if membership[kind] != bool(profile.get(f"inside_{kind}", True)):
            geofence_event.apply_event(
                {
                    "detail": {
                        "DeviceId": elder_id,
                        "GeofenceId": f"{elder_id}-{kind}",
                        "EventType": "ENTER" if membership[kind] else "EXIT",
                        "SampleTime": at,
                        "Position": [ping.lon, ping.lat],
                    }
                },
                None,
            )
    profile = store.get_profile(elder_id)
    geofence_event.confirm_home(elder_id, ping.tst, membership["home"])
    profile = store.get_profile(elder_id)
    weather = profile.get("weather", {})
    sunset = weather.get("sunset_utc")
    conditions = risk.Conditions(
        (timestamp(sunset) - ping.tst) / 60 if sunset else float(weather.get("minutes_to_sunset", 60)),
        float(weather.get("temp_c", 20)),
        float(weather.get("visibility_m", 2000)),
    )
    walk = risk.WalkState(
        membership["corridor"],
        max(0, (ping.tst - timestamp(profile.get("walk_started_at") or at)) / 60),
        float(profile.get("usual_walk_min", 35)),
        max(0, (ping.tst - previous) / 60),
    )
    accounted = timestamp(profile.get("budget_accounted_at") or iso(previous))
    minutes = max(0, (ping.tst - accounted) / 60)
    budget = (
        100
        if profile.get("inside_home", True)
        else risk.step(float(profile.get("risk_budget", 100)), walk, conditions, minutes)
    )
    fields = {
        "last_lat": ping.lat,
        "last_lon": ping.lon,
        "accuracy_m": ping.acc,
        "last_ping_at": at,
        "risk_budget": budget,
        "inside_corridor": membership["corridor"],
        "budget_accounted_at": iso(max(ping.tst, accounted)),
    }
    if ping.batt is not None:
        fields["battery_pct"] = ping.batt
    store.put_ping(elder_id, at, ping.lat, ping.lon, ping.acc, ping.batt)
    fields.update(fire_actions(elder_id, profile, budget, at))
    store.update_profile(elder_id, **fields)
    return result(elder_id, {**profile, **fields}, risk.drain_per_min(walk, conditions))


def fire_actions(elder_id, profile, budget, at):
    fields = {}
    walk_id = profile.get("walk_started_at") or at
    detail = {"elder_id": elder_id, "budget": budget, "walk_id": walk_id}
    if budget <= risk.NUDGE_AT and not profile.get("nudge_sent"):
        try:
            push.wrist_nudge(elder_id, "Papa, andhera ho gaya hai. Ghar chaliye.")
        except Exception as exc:  # noqa: BLE001 - a push provider cannot prevent risk escalation
            fields["last_delivery_error"] = f"wrist_nudge: {type(exc).__name__}"
            log.error("Wrist nudge failed for %s (%s); continuing risk actions", elder_id, type(exc).__name__)
        emit("Raasta.RiskAction", {**detail, "action": "NUDGE"})
        fields["nudge_sent"] = True
    if budget <= risk.ASK_PAPA_AT and not profile.get("ask_sent"):
        incident_id = "inc-" + hashlib.sha256(f"{elder_id}:{walk_id}".encode()).hexdigest()[:24]
        store.create_incident(elder_id, incident_id)
        if fields.get("last_delivery_error"):
            store.append_timeline(elder_id, incident_id, "DELIVERY_FAILED", fields["last_delivery_error"])
        emit("Raasta.RiskAction", {**detail, "action": "ASK_PAPA", "incident_id": incident_id})
        fields["ask_sent"] = True
    if budget <= 0 and not profile.get("escalate_sent"):
        emit("Raasta.RiskAction", {**detail, "action": "ESCALATE"})
        fields["escalate_sent"] = True
    return fields


def tick_silent(elder_id, now=None):
    """Scheduled real-phone check. Demo time advances exclusively through simulator samples."""
    now = now or datetime.now(UTC).timestamp()
    with store.elder_lock(elder_id):
        p = store.get_profile(elder_id)
        if not p or p.get("inside_home", True) or not p.get("last_ping_at"):
            return
        silent_since = timestamp(p["last_ping_at"]) + risk.SIGNAL_LOST_AFTER_MIN * 60
        start = max(silent_since, timestamp(p.get("budget_accounted_at") or p["last_ping_at"]))
        if now <= start:
            return
        weather = p.get("weather", {})
        sunset = weather.get("sunset_utc")
        c = risk.Conditions(
            (timestamp(sunset) - now) / 60 if sunset else float(weather.get("minutes_to_sunset", 60)),
            float(weather.get("temp_c", 20)),
            float(weather.get("visibility_m", 2000)),
        )
        w = risk.WalkState(
            bool(p.get("inside_corridor", True)),
            (now - timestamp(p["walk_started_at"])) / 60,
            float(p.get("usual_walk_min", 35)),
            (now - timestamp(p["last_ping_at"])) / 60,
        )
        budget = risk.step(float(p.get("risk_budget", 100)), w, c, (now - start) / 60)
        fields = fire_actions(elder_id, p, budget, iso(now))
        store.update_profile(elder_id, risk_budget=budget, budget_accounted_at=iso(now), **fields)


def result(elder_id, profile, drain):
    budget = float(profile.get("risk_budget", 100))
    return {
        "elder_id": elder_id,
        "state": "HOME"
        if profile.get("inside_home", True)
        else "ALERT"
        if store.get_active_incident(elder_id)
        else "WALKING",
        "risk_budget": budget,
        "drain_per_min": drain,
        "action": risk.action_for(budget).value,
        "inside_corridor": bool(profile.get("inside_corridor", True)),
    }
