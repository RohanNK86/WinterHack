"""Rescue operations. Identity comes only from Gateway's verified JWT claims."""

import json
import math
import os
import re
from datetime import UTC, datetime, timedelta, timezone

import boto3
from botocore.exceptions import ClientError
from fastapi import HTTPException

from raasta import authz, store


def fail(status, code, reason, **extra):
    raise HTTPException(status, detail=dict(error=code, reason=reason, **extra))


def identity(request):
    claims = (
        request.scope.get("aws.event", {})
        .get("requestContext", {})
        .get("authorizer", {})
        .get("jwt", {})
        .get("claims", {})
    )
    if not claims.get("sub"):
        fail(401, "UNAUTHORIZED", "A verified Cognito login is required")
    groups = claims.get("cognito:groups", [])
    if isinstance(groups, str):
        groups = re.split(r"[,\s]+", groups.strip("[]").replace('"', "").replace("'", ""))
    roles = tuple(
        {"family": "Family", "familyadmin": "FamilyAdmin", "neighbour": "Neighbour", "guard": "Guard"}[g.strip()]
        for g in groups
        if g.strip() in ("family", "familyadmin", "neighbour", "guard")
    )
    return authz.Principal("Responder", claims.get("cognito:username", claims.get("username", claims["sub"])), roles)


def profile(elder):
    item = store.get_profile(elder)
    if not item:
        fail(404, "NOT_FOUND", "Elder profile is missing")
    return item


def check(elder, principal, action, resource_type, resource_id, incident=None, audit_reason=None, **extra):
    p = profile(elder)
    ctx = authz.Context(
        inside_home=bool(p.get("inside_home", True)),
        incident_status=incident["status"] if incident else "NONE",
        notified_responders=list(incident.get("notified", [])) if incident else [],
        proof_source=authz.API_REQUEST,
        **extra,
    )
    decision = authz.authorize(principal, action, resource_type, resource_id, ctx)
    audit_context = ctx.to_cedar()
    if audit_reason is not None:
        audit_context["reason"] = audit_reason
    store.write_audit(elder, f"{principal.type}::{principal.id}", action, resource_id, decision, audit_context)
    if not decision.allowed:
        fail(
            403,
            "FORBIDDEN",
            "Papa is home. Live location is private."
            if p.get("inside_home") and action == "ReadLiveLocation"
            else "Cedar denied this action.",
            policy=",".join(store.policy_names(decision)) or "default-deny",
        )
    return decision


def status(elder):
    p = profile(elder)
    inc = store.get_active_incident(elder)
    public_inc = (
        {k: inc.get(k) for k in ("incident_id", "status", "stage", "opened_at", "notified", "timeline")}
        if inc
        else None
    )
    started, returned = p.get("walk_started_at"), p.get("returned_at")
    from raasta.sim import timestamp

    weather = p.get("weather", {})
    sunset = timestamp(weather["sunset_utc"]) if weather.get("sunset_utc") else None
    at = (
        timestamp(p["last_ping_at"])
        if elder == "papa-demo" and p.get("last_ping_at")
        else datetime.now(UTC).timestamp()
    )
    public_weather = {
        "temp_c": weather.get("temp_c"),
        "visibility_m": weather.get("visibility_m"),
        "sunset_local": datetime.fromtimestamp(sunset, timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M")
        if sunset
        else weather.get("sunset_local"),
        "minutes_to_sunset": (sunset - at) / 60 if sunset else weather.get("minutes_to_sunset"),
    }

    return {
        "elder_id": elder,
        "display_name": p.get("display_name", "Papa"),
        "state": "HOME" if p.get("inside_home", True) else "ALERT" if inc else "WALKING",
        "risk_budget": p.get("risk_budget", 100),
        "weather": public_weather,
        "last_walk": {
            "started_at": started,
            "returned_at": returned,
            "duration_min": (timestamp(returned) - timestamp(started)) / 60 if returned and started else None,
        },
        "phone": {"battery_pct": p.get("battery_pct"), "last_ping_at": p.get("last_ping_at")},
        "incident": public_inc,
        "location": "Use GET /elder/location (Cedar-gated)" if inc else None,
    }


def location(elder, principal):
    from raasta.sim import distance_m

    p = profile(elder)
    decision = check(elder, principal, "ReadLiveLocation", "Elder", elder, store.get_active_incident(elder))
    if p.get("last_lat") is None or p.get("last_lon") is None:
        fail(409, "NO_FIX", "No GPS position is available")
    client = boto3.client("location")
    pos = [float(p["last_lon"]), float(p["last_lat"])]
    home = [float(p["home_lon"]), float(p["home_lat"])]
    places = client.search_place_index_for_position(IndexName=os.environ["PLACE_INDEX"], Position=pos, MaxResults=1)
    route = client.calculate_route(
        CalculatorName=os.environ["ROUTE_CALCULATOR"],
        DeparturePosition=pos,
        DestinationPosition=home,
        TravelMode="Walking",
        IncludeLegGeometry=True,
        DistanceUnit="Kilometers",
    )
    return {
        "elder_id": elder,
        "lat": pos[1],
        "lon": pos[0],
        "accuracy_m": p.get("accuracy_m"),
        "at": p.get("last_ping_at"),
        "place": places["Results"][0]["Place"]["Label"] if places.get("Results") else "",
        "heading_from_home_m": distance_m(pos[1], pos[0], home[1], home[0]),
        "route_home": {
            "distance_m": route["Summary"]["Distance"] * 1000,
            "duration_min": route["Summary"]["DurationSeconds"] / 60,
            "geometry": [point for leg in route["Legs"] for point in leg.get("Geometry", {}).get("LineString", [])],
        },
        "policy": ",".join(store.policy_names(decision)),
    }


def find_incident(elder, incident_id):
    inc = store.get_incident(elder, incident_id)
    if not inc or inc["status"] == "CLOSED":
        fail(409, "INCIDENT_INACTIVE", "Incident is missing or already closed")
    return inc


def resume(elder, incident, outcome):
    token = incident.get("current_task_token")
    if not token:
        fail(409, "STAGE_PENDING", "The workflow is preparing the next stage; retry shortly")
    try:
        store.claim_token(elder, incident["incident_id"], token, token)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            fail(409, "ALREADY_RESPONDED", "Another response has already consumed this stage")
        raise
    try:
        boto3.client("stepfunctions").send_task_success(taskToken=token, output=json.dumps({"outcome": outcome}))
    except ClientError as exc:
        fail(409, "TOKEN_UNAVAILABLE", exc.response["Error"]["Code"])
    store.append_timeline(elder, incident["incident_id"], outcome)


def respond(elder, body, principal, outcome):
    try:
        with store.elder_lock(elder):
            return _respond(elder, body, principal, outcome)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            fail(409, "STATE_BUSY", "The workflow is updating; retry shortly")
        raise


def _respond(elder, body, principal, outcome):
    from raasta.sim import distance_m

    inc = find_incident(elder, body["incident_id"])
    if outcome in ("ACCEPT", "DECLINE"):
        check(elder, principal, "ReadLiveLocation", "Elder", elder, inc)
        if inc["status"] != "ACTIVE_OUTSIDE_HOME":
            fail(409, "INVALID_STATE", "Paging has stopped")
    elif outcome == "WITH_RESPONDER":
        p = profile(elder)
        if p.get("last_lat") is None:
            fail(409, "NO_FIX", "No GPS position is available")
        distance = distance_m(body["lat"], body["lon"], p["last_lat"], p["last_lon"])
        check(
            elder,
            principal,
            "MarkWithResponder",
            "Incident",
            inc["incident_id"],
            inc,
            responder_distance_m=math.ceil(distance),
        )
    else:
        check(
            elder,
            principal,
            "CloseIncidentWithReason",
            "Incident",
            inc["incident_id"],
            inc,
            reason_given=bool(body.get("reason", "").strip()),
            audit_reason=body.get("reason", "").strip(),
        )
        store.append_timeline(elder, inc["incident_id"], "ADMIN_CLOSE_REASON", body["reason"].strip())
    resume(elder, inc, outcome)
    if outcome == "WITH_RESPONDER":
        store.update_incident(elder, inc["incident_id"], status="WITH_RESPONDER")
    elif outcome == "ADMIN_CLOSED":
        store.update_incident(
            elder,
            inc["incident_id"],
            status="CLOSED",
            reason=body["reason"].strip(),
            closed_at=store.now_iso(),
            closed_by=principal.id,
            proof_source=authz.API_REQUEST,
        )
        store.update_profile(elder, active_incident_id=None)
    return {"ok": True, **({"status": "WITH_RESPONDER"} if outcome == "WITH_RESPONDER" else {})}
