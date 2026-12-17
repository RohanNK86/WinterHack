"""DynamoDB access for RaastaTable (schema: contracts/CONTRACT.md section 3). Owner: Rohan.

Shared by everyone: import these helpers instead of writing raw keys, so the schema lives in one place.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import time
from datetime import datetime, timezone
from functools import lru_cache

import boto3


@lru_cache(maxsize=1)
def table():
    return boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "RaastaTable"))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def elder_pk(elder_id: str) -> str:
    return f"ELDER#{elder_id}"


def get_profile(elder_id: str) -> dict | None:
    return table().get_item(Key={"PK": elder_pk(elder_id), "SK": "PROFILE"}).get("Item")


def update_profile(elder_id: str, **fields) -> None:
    if not fields:
        return
    names = {f"#{k}": k for k in fields}
    values = {f":{k}": v for k, v in fields.items()}
    table().update_item(
        Key={"PK": elder_pk(elder_id), "SK": "PROFILE"},
        UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in fields),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def write_audit(elder_id: str, principal: str, action: str, resource: str, decision, context: dict) -> None:
    """Record every Cedar decision. `decision` is raasta.authz.Decision."""
    digest = hashlib.sha256(json.dumps(context, sort_keys=True, default=str).encode()).hexdigest()[:16]
    table().put_item(Item={
        "PK": elder_pk(elder_id),
        "SK": f"AUDIT#{now_iso()}#{secrets.token_hex(3)}",
        "principal": principal, "action": action, "resource": resource,
        "decision": "ALLOW" if decision.allowed else "DENY",
        "policy_ids": list(decision.reasons), "engine": decision.engine,
        "context_digest": digest,
        "ttl": int(time.time()) + 365 * 86400,
    })
