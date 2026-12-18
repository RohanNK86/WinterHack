"""EventBridge target for `Location Geofence Event` (owner: Rohan).

EXIT home       -> start walk, budget 100, inside_home=False
ENTER home      -> set home_enter_pending_at (debounce); the next ping >= 60 s later still inside
                   home confirms. Only then: Cedar CloseIncident as System::"geofence-handler" with
                   proof_source=LOCATION_HOME_ENTER_CONFIRMED, SendTaskSuccess {"outcome": "HOME"},
                   put Raasta.IncidentClosed and notify the responders already alerted.
ENTER/EXIT corridor -> inside_corridor flag.
This is the ONLY module allowed to use raasta.authz.HOME_ENTER_CONFIRMED (tests/test_safety_code.py greps for it).
"""

import logging

from raasta import authz, push, store, walks

log = logging.getLogger("raasta.geofence")


def handler(event, context):
    if event.get("signal_tick"):
        from raasta.sim import tick_silent

        return tick_silent("papa")
    with store.elder_lock(event["detail"]["DeviceId"]):
        return apply_event(event, context)


def apply_event(event, context):
    from raasta.sim import iso, timestamp

    detail = event["detail"]
    elder = detail["DeviceId"]
    profile = store.get_profile(elder)
    if not profile:
        return
    fence = detail["GeofenceId"]
    kind = next((k for k in ("home", "corridor") if fence in (k, f"{elder}-{k}")), None)
    if not kind or detail["EventType"] not in ("ENTER", "EXIT"):
        return
    at = timestamp(detail["SampleTime"])
    previous = profile.get(f"{kind}_event_at")
    if previous and timestamp(previous) >= at:
        return
    entering = detail["EventType"] == "ENTER"
    fields = {f"{kind}_event_at": iso(at)}
    if kind == "corridor":
        fields["inside_corridor"] = entering
    elif entering:
        if not profile.get("home_enter_pending_at"):
            fields["home_enter_pending_at"] = iso(at)
    else:
        fields.update(inside_home=False, home_enter_pending_at=None)
        if profile.get("inside_home", True) and not store.get_active_incident(elder):
            fields.update(
                walk_started_at=iso(at),
                budget_accounted_at=iso(at),
                risk_budget=100,
                nudge_sent=False,
                ask_sent=False,
                escalate_sent=False,
                returned_at=None,
            )
    store.update_profile(elder, **fields)


def confirm_home(elder, sample_time, still_inside):
    from raasta.rescue import resume
    from raasta.sim import emit, iso, timestamp

    profile = store.get_profile(elder)
    pending = profile.get("home_enter_pending_at")
    if not still_inside:
        if pending:
            store.update_profile(elder, home_enter_pending_at=None)
        return False
    if not pending or sample_time - timestamp(pending) < 60:
        return False
    incident = store.get_active_incident(elder)
    if incident:
        ctx = authz.Context(
            incident_status=incident["status"], inside_home=True, proof_source=authz.HOME_ENTER_CONFIRMED
        )
        decision = authz.authorize(
            authz.Principal("System", "geofence-handler"), "CloseIncident", "Incident", incident["incident_id"], ctx
        )
        store.write_audit(
            elder, "System::geofence-handler", "CloseIncident", incident["incident_id"], decision, ctx.to_cedar()
        )
        if not decision.allowed:
            return False
        if incident.get("current_task_token") and incident.get("token_claim") != incident["current_task_token"]:
            resume(elder, incident, "HOME")
        store.update_incident(
            elder,
            incident["incident_id"],
            status="CLOSED",
            closed_at=iso(sample_time),
            closed_by="geofence-handler",
            proof_source=authz.HOME_ENTER_CONFIRMED,
        )
        store.append_timeline(elder, incident["incident_id"], "CLOSED", "GPS home confirmed")
        emit(
            "Raasta.IncidentClosed",
            {
                "incident_id": incident["incident_id"],
                "closed_by": "geofence-handler",
                "proof_source": authz.HOME_ENTER_CONFIRMED,
            },
        )
    store.update_profile(
        elder,
        inside_home=True,
        home_enter_pending_at=None,
        returned_at=iso(sample_time),
        risk_budget=100,
        active_incident_id=None,
    )
    if incident:
        notify_home(elder, incident)
    try:
        walks.record_walk(elder, profile.get("walk_started_at"), pending)
    except Exception as exc:  # the incident and return have already been saved
        log.error("Walk summary failed for %s (%s)", elder, type(exc).__name__)
    return True


def notify_home(elder, incident):
    """Best-effort reassurance after saving GPS closure; never page new responders."""
    recipients = list(incident.get("notified", []))
    if not recipients:
        return
    incident_id = incident["incident_id"]
    try:
        ctx = authz.Context(
            incident_status="CLOSED",
            inside_home=True,
            notified_responders=recipients,
            proof_source=authz.HOME_ENTER_CONFIRMED,
        )
        decision = authz.authorize(
            authz.Principal("System", "geofence-handler"), "NotifyFamily", "Incident", incident_id, ctx
        )
        store.write_audit(elder, "System::geofence-handler", "NotifyFamily", incident_id, decision, ctx.to_cedar())
        if not decision.allowed:
            raise PermissionError("Cedar denied the home notification")
        push.family_alert(
            elder, recipients, "Papa is home", "GPS confirmed Papa is home. This incident is closed.", "/home"
        )
    except Exception as exc:  # noqa: BLE001 - notification failures cannot undo confirmed GPS closure
        log.error("Home notification failed for %s (%s)", elder, type(exc).__name__)
        store.append_timeline(elder, incident_id, "DELIVERY_FAILED", f"home notification: {type(exc).__name__}")
