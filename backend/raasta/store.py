"""DynamoDB access for RaastaTable (schema: contracts/CONTRACT.md section 3). Owner: Rohan.

Shared by everyone: import these helpers instead of writing raw keys, so the schema lives in one place.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError


def dynamo(value):
    """DynamoDB rejects Python floats, including those nested in weather/timelines."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: dynamo(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [dynamo(v) for v in value]
    return value


@lru_cache(maxsize=1)
def table():
    return boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "RaastaTable"))


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def elder_pk(elder_id: str) -> str:
    return f"ELDER#{elder_id}"


def get_profile(elder_id: str) -> dict | None:
    return table().get_item(Key={"PK": elder_pk(elder_id), "SK": "PROFILE"}, ConsistentRead=True).get("Item")


def update_profile(elder_id: str, **fields) -> None:
    if not fields:
        return
    names = {f"#{k}": k for k in fields}
    values = {f":{k}": dynamo(v) for k, v in fields.items()}
    table().update_item(
        Key={"PK": elder_pk(elder_id), "SK": "PROFILE"},
        UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in fields),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def write_audit(elder_id: str, principal: str, action: str, resource: str, decision, context: dict) -> None:
    """Record every Cedar decision. `decision` is raasta.authz.Decision."""
    digest = hashlib.sha256(json.dumps(context, sort_keys=True, default=str).encode()).hexdigest()[:16]
    table().put_item(
        Item={
            "PK": elder_pk(elder_id),
            "SK": f"AUDIT#{now_iso()}#{secrets.token_hex(3)}",
            "principal": principal,
            "action": action,
            "resource": resource,
            "decision": "ALLOW" if decision.allowed else "DENY",
            "policy_ids": policy_names(decision),
            "engine": decision.engine,
            "context_digest": digest,
            "reason": context.get("reason", ""),
            "ttl": int(time.time()) + 365 * 86400,
        }
    )


def policy_names(decision):
    """cedarpy diagnostics use positional ids; expose the policies' stable @id labels."""
    if decision.engine != "local":
        return list(decision.reasons)
    from raasta.authz import POLICY_DIR

    labels = {}
    for index, path in enumerate(sorted(POLICY_DIR.glob("*.cedar"))):
        match = re.search(r'@id\("([^\"]+)"\)', path.read_text())
        if match:
            labels[f"policy{index}"] = match.group(1)
    return [labels.get(reason, reason) for reason in decision.reasons]


def query_rows(elder_id: str, prefix: str, *, limit: int | None = None, reverse=False) -> list[dict]:
    return _query(elder_id, Key("SK").begins_with(prefix), limit=limit, reverse=reverse)


def _query(elder_id, sort_key, *, limit=None, reverse=False):
    args = {
        "KeyConditionExpression": Key("PK").eq(elder_pk(elder_id)) & sort_key,
        "ScanIndexForward": not reverse,
        "ConsistentRead": True,
    }
    rows = []
    while True:
        if limit is not None:
            args["Limit"] = limit - len(rows)
        result = table().query(**args)
        rows.extend(result["Items"])
        if not result.get("LastEvaluatedKey") or (limit is not None and len(rows) >= limit):
            return rows
        args["ExclusiveStartKey"] = result["LastEvaluatedKey"]


def get_responders(elder_id: str) -> list[dict]:
    return query_rows(elder_id, "RESP#")


def read_memory_book(elder_id: str) -> list[dict]:
    return query_rows(elder_id, "MEM#")


def get_questions(elder_id: str) -> list[dict]:
    return query_rows(elder_id, "Q#")


def get_incident(elder_id: str, incident_id: str) -> dict | None:
    return table().get_item(Key={"PK": elder_pk(elder_id), "SK": f"INC#{incident_id}"}, ConsistentRead=True).get("Item")


def get_active_incident(elder_id: str) -> dict | None:
    profile = get_profile(elder_id) or {}
    incident_id = profile.get("active_incident_id")
    incident = get_incident(elder_id, incident_id) if incident_id else None
    return incident if incident and incident["status"] != "CLOSED" else None


def create_incident(elder_id: str, incident_id: str) -> dict:
    item = {
        "PK": elder_pk(elder_id),
        "SK": f"INC#{incident_id}",
        "incident_id": incident_id,
        "status": "ACTIVE_OUTSIDE_HOME",
        "stage": "ASK_PAPA",
        "notified": [],
        "timeline": [],
        "opened_at": now_iso(),
        "GSI1PK": "INC_STATUS#ACTIVE_OUTSIDE_HOME",
        "GSI1SK": now_iso(),
    }
    try:
        table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
    update_profile(elder_id, active_incident_id=incident_id)
    return get_incident(elder_id, incident_id)


def update_incident(elder_id: str, incident_id: str, **fields):
    if "status" in fields:
        fields["GSI1PK"] = f"INC_STATUS#{fields['status']}"
    table().update_item(
        Key={"PK": elder_pk(elder_id), "SK": f"INC#{incident_id}"},
        UpdateExpression="SET " + ", ".join(f"#f{i}=:v{i}" for i in range(len(fields))),
        ExpressionAttributeNames={f"#f{i}": k for i, k in enumerate(fields)},
        ExpressionAttributeValues={f":v{i}": dynamo(v) for i, v in enumerate(fields.values())},
        ConditionExpression="attribute_exists(PK)",
    )


def set_task_token(elder_id, incident_id, token, stage):
    update_incident(elder_id, incident_id, current_task_token=token, stage=stage)


def set_incident_status(elder_id, incident_id, status):
    update_incident(elder_id, incident_id, status=status)


def append_timeline(elder_id, incident_id, event, detail=""):
    table().update_item(
        Key={"PK": elder_pk(elder_id), "SK": f"INC#{incident_id}"},
        UpdateExpression="SET timeline=list_append(if_not_exists(timeline,:empty),:entry)",
        ExpressionAttributeValues={":empty": [], ":entry": [{"at": now_iso(), "event": event, "detail": detail}]},
        ConditionExpression="attribute_exists(PK)",
    )


def add_notified(elder_id, incident_id, user_id):
    # Optimistic compare-and-swap preserves list shape and prevents lost concurrent additions.
    while True:
        old = get_incident(elder_id, incident_id)["notified"]
        if user_id in old:
            return
        try:
            table().update_item(
                Key={"PK": elder_pk(elder_id), "SK": f"INC#{incident_id}"},
                UpdateExpression="SET notified=:new",
                ConditionExpression="notified=:old",
                ExpressionAttributeValues={":old": old, ":new": [*old, user_id]},
            )
            return
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise


def put_ping(elder_id, at, lat, lon, acc=None, batt=None):
    timestamp = datetime.fromisoformat(at).timestamp()
    table().put_item(
        Item=dynamo(
            {
                "PK": elder_pk(elder_id),
                "SK": f"PING#{at}",
                "lat": lat,
                "lon": lon,
                "acc": acc,
                "batt": batt,
                "ttl": int(timestamp) + 7 * 86400,
            }
        )
    )


def get_walk_pings(elder_id: str, started_at: str, ended_at: str) -> list[dict]:
    """Read the walk's unexpired fixes, including the fix at the home boundary."""
    rows = _query(elder_id, Key("SK").between(f"PING#{started_at}", f"PING#{ended_at}"))
    now = int(time.time())
    return [
        {"at": row["SK"].removeprefix("PING#"), "lat": row["lat"], "lon": row["lon"], "acc": row.get("acc")}
        for row in rows if row.get("ttl", now + 1) > now
    ]


def put_walk(elder_id: str, walk_started_at: str, summary: dict) -> bool:
    """Write one row per start time. Demo seeds may never replace recorded walks."""
    started = datetime.fromisoformat(walk_started_at).astimezone(UTC)
    item = dynamo({
        **summary,
        "PK": elder_pk(elder_id),
        "SK": f"WALK#{started.isoformat(timespec='seconds')}",
        "ttl": int(started.timestamp()) + 365 * 86400,
    })
    try:
        if item.get("seeded"):
            table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
        else:
            table().put_item(Item=item)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
    return True


def get_walks(elder_id: str) -> list[dict]:
    now = int(time.time())
    return [row for row in query_rows(elder_id, "WALK#") if row.get("ttl", now + 1) > now]


def claim_token(elder_id, incident_id, token, claim):
    """Exactly one responder may consume a stage token."""
    table().update_item(
        Key={"PK": elder_pk(elder_id), "SK": f"INC#{incident_id}"},
        UpdateExpression="SET token_claim=:claim",
        ConditionExpression="current_task_token=:token AND (attribute_not_exists(token_claim) OR token_claim<>:token)",
        ExpressionAttributeValues={":token": token, ":claim": claim},
    )


@contextmanager
def elder_lock(elder_id):
    """Serialize GPS and geofence updates; abandoned leases expire after 90 seconds."""
    owner = secrets.token_hex(16)
    key = {"PK": elder_pk(elder_id), "SK": "LOCK#STATE"}
    table().put_item(
        Item={**key, "owner": owner, "ttl": int(time.time()) + 90},
        ConditionExpression="attribute_not_exists(PK) OR #ttl < :now",
        ExpressionAttributeNames={"#ttl": "ttl"},
        ExpressionAttributeValues={":now": int(time.time())},
    )
    try:
        yield
    finally:
        table().delete_item(
            Key=key,
            ConditionExpression="#owner=:owner",
            ExpressionAttributeNames={"#owner": "owner"},
            ExpressionAttributeValues={":owner": owner},
        )
