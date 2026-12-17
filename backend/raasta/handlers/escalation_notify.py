"""Step Functions waitForTaskToken task (owner: Rohan; calls Chaithanya's raasta.voice for calls).

Input: {"stage": "ASK_PAPA|DAUGHTER|NEIGHBOUR|GUARD|EVERYONE", "incident_id", "elder_id", "token"}
1. Save token as incident.current_task_token; append stage to incident.timeline.
2. Cedar NotifyFamily as System::"escalation" (skip for ASK_PAPA, which calls Papa himself).
3. ASK_PAPA -> raasta.voice.call_papa(flow="ask-papa"); others -> add responder to `notified`,
   SNS SMS with deep link /rescue?incident=<id>, raasta.voice.call_responder(...).
Return nothing; the run resumes when someone calls SendTaskSuccess, or the stage times out.
"""

import json
import os

import boto3
from botocore.exceptions import ClientError

from raasta import authz, push, store, voice


class StateBusy(RuntimeError):
    """Retryable workflow error while a GPS/geofence update owns the elder lease."""


def handler(event, context):
    if event.get("detail-type") == "Raasta.RiskAction":
        detail = event["detail"]
        if detail["action"] == "ASK_PAPA":
            try:
                response = boto3.client("stepfunctions").start_execution(
                    stateMachineArn=os.environ["STATE_MACHINE_ARN"],
                    name=detail["incident_id"],
                    input=json.dumps({k: detail[k] for k in ("elder_id", "incident_id")}, sort_keys=True),
                )
                store.update_incident(detail["elder_id"], detail["incident_id"], execution_arn=response["executionArn"])
            except ClientError as exc:
                if exc.response["Error"]["Code"] != "ExecutionAlreadyExists":
                    raise
        return
    acquired = False
    try:
        with store.elder_lock(event["elder_id"]):
            acquired = True
            return notify_stage(event)
    except ClientError as exc:
        if not acquired and exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise StateBusy("GPS state update is in progress") from exc
        raise


def delivery(elder, incident_id, function, *args):
    """Keep the token alive when a provider fails so timeout advances the safety ladder."""
    try:
        return function(*args)
    except Exception as exc:  # noqa: BLE001 - provider failures must leave the safety timeout running
        store.append_timeline(elder, incident_id, "DELIVERY_FAILED", f"{function.__name__}: {type(exc).__name__}")
        return None


def notify_stage(event):
    elder, incident_id, stage, token = (event[k] for k in ("elder_id", "incident_id", "stage", "token"))
    incident = store.get_incident(elder, incident_id)
    if not incident:
        raise ValueError("Incident is missing")
    # Home may have been confirmed between workflow tasks.
    if incident["status"] == "CLOSED":
        outcome = "ADMIN_CLOSED" if incident.get("reason") else "HOME"
        boto3.client("stepfunctions").send_task_success(taskToken=token, output=json.dumps({"outcome": outcome}))
        return
    store.set_task_token(elder, incident_id, token, stage)
    store.append_timeline(elder, incident_id, stage)
    if stage == "WITH_RESPONDER" or stage.endswith("_ON_THE_WAY"):
        return
    if stage == "ASK_PAPA":
        delivery(elder, incident_id, voice.call_papa, elder, incident_id, "ask-papa")
        return
    # A WITH_RESPONDER wait can time out and resume the ladder.
    if incident["status"] == "WITH_RESPONDER":
        store.update_incident(elder, incident_id, status="ACTIVE_OUTSIDE_HOME")
        incident["status"] = "ACTIVE_OUTSIDE_HOME"
    ctx = authz.Context(
        incident_status=incident["status"],
        inside_home=bool((store.get_profile(elder) or {}).get("inside_home", True)),
        notified_responders=list(incident.get("notified", [])),
    )
    decision = authz.authorize(authz.Principal("System", "escalation"), "NotifyFamily", "Incident", incident_id, ctx)
    store.write_audit(elder, "System::escalation", "NotifyFamily", incident_id, decision, ctx.to_cedar())
    if not decision.allowed:
        raise PermissionError("Cedar denied NotifyFamily")
    roles = {
        "DAUGHTER": {"daughter", "son"},
        "NEIGHBOUR": {"neighbour"},
        "GUARD": {"guard"},
        "EVERYONE": {"daughter", "son", "neighbour", "guard"},
    }
    if stage not in roles:
        raise ValueError(f"Unknown stage: {stage}")
    for responder in store.get_responders(elder):
        if responder["role"] in roles[stage]:
            user_id = responder.get("user_id") or responder["SK"].split("#")[-1]
            store.add_notified(elder, incident_id, user_id)
            delivery(elder, incident_id, voice.call_responder, elder, incident_id, responder, stage)
            delivery(
                elder,
                incident_id,
                push.family_alert,
                elder,
                [user_id],
                "Papa needs help",
                "Please check Papa's walk. Emergency: 112",
                f"/rescue?incident={incident_id}",
            )
