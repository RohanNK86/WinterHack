"""ConsentGuard: every location read, incident close, page and agent tool call goes through here.

One set of Cedar policies (policies/*.cedar), two engines:
  - AUTHZ_ENGINE=local : cedarpy in-process (tests, local dev, fallback)
  - AUTHZ_ENGINE=avp   : Amazon Verified Permissions IsAuthorized (deployed)

The *caller* builds the context, so the rule that matters most is in code, not policy:
`proof_source` is set to LOCATION_HOME_ENTER_CONFIRMED only by the geofence handler
(raasta.handlers.geofence_event). Every HTTP route passes proof_source="API_REQUEST".
tests/test_safety.py checks both halves.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

POLICY_DIR = Path(os.environ.get("RAASTA_POLICY_DIR", Path(__file__).resolve().parents[2] / "policies"))
HOME_ENTER_CONFIRMED = "LOCATION_HOME_ENTER_CONFIRMED"
API_REQUEST = "API_REQUEST"


@dataclass(frozen=True)
class Principal:
    type: str            # Responder | Agent | System
    id: str
    roles: tuple[str, ...] = ()   # e.g. ("Family", "FamilyAdmin"), ("Neighbour",), ("Guard",)


@dataclass
class Context:
    incident_status: str = "NONE"
    inside_home: bool = False
    notified_responders: list[str] = field(default_factory=list)   # Responder ids
    proof_source: str | None = None
    responder_distance_m: int | None = None
    reason_given: bool | None = None

    def to_cedar(self) -> dict:
        ctx: dict = {
            "incident_status": self.incident_status,
            "inside_home": self.inside_home,
            "notified_responders": [{"__entity": {"type": "Responder", "id": r}} for r in self.notified_responders],
        }
        if self.proof_source is not None:
            ctx["proof_source"] = self.proof_source
        if self.responder_distance_m is not None:
            ctx["responder_distance_m"] = int(self.responder_distance_m)
        if self.reason_given is not None:
            ctx["reason_given"] = self.reason_given
        return ctx


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reasons: tuple[str, ...]   # policy ids that determined the decision
    engine: str


@lru_cache(maxsize=1)
def policy_text() -> str:
    return "\n".join(p.read_text() for p in sorted(POLICY_DIR.glob("*.cedar")))


@lru_cache(maxsize=1)
def schema_text() -> str:
    return (POLICY_DIR / "raasta.cedarschema").read_text()


def _entities(principal: Principal, resource_type: str, resource_id: str) -> list[dict]:
    roles = [{"uid": {"type": "Role", "id": r}, "attrs": {}, "parents": []} for r in principal.roles]
    return [
        {
            "uid": {"type": principal.type, "id": principal.id},
            "attrs": {},
            "parents": [{"type": "Role", "id": r} for r in principal.roles] if principal.type == "Responder" else [],
        },
        {"uid": {"type": resource_type, "id": resource_id}, "attrs": {}, "parents": []},
        *roles,
    ]


def _local(principal: Principal, action: str, resource_type: str, resource_id: str, ctx: Context) -> Decision:
    import cedarpy

    result = cedarpy.is_authorized(
        {
            "principal": {"type": principal.type, "id": principal.id},
            "action": {"type": "Action", "id": action},
            "resource": {"type": resource_type, "id": resource_id},
            "context": ctx.to_cedar(),
        },
        policy_text(),
        _entities(principal, resource_type, resource_id),
        schema=schema_text(),
    )
    reasons = tuple(getattr(result.diagnostics, "reasons", []) or [])
    return Decision(allowed=result.allowed, reasons=reasons, engine="local")


def _avp_value(v):
    if isinstance(v, bool):
        return {"boolean": v}
    if isinstance(v, int):
        return {"long": v}
    if isinstance(v, str):
        return {"string": v}
    if isinstance(v, list):
        return {"set": [_avp_value(x) for x in v]}
    if isinstance(v, dict) and "__entity" in v:
        e = v["__entity"]
        return {"entityIdentifier": {"entityType": e["type"], "entityId": e["id"]}}
    raise TypeError(f"unsupported context value {v!r}")


def _avp(principal: Principal, action: str, resource_type: str, resource_id: str, ctx: Context) -> Decision:
    import boto3

    client = boto3.client("verifiedpermissions")
    entity_list = [
        {
            "identifier": {"entityType": e["uid"]["type"], "entityId": e["uid"]["id"]},
            "parents": [{"entityType": p["type"], "entityId": p["id"]} for p in e["parents"]],
        }
        for e in _entities(principal, resource_type, resource_id)
    ]
    resp = client.is_authorized(
        policyStoreId=os.environ["AVP_POLICY_STORE_ID"],
        principal={"entityType": principal.type, "entityId": principal.id},
        action={"actionType": "Action", "actionId": action},
        resource={"entityType": resource_type, "entityId": resource_id},
        context={"contextMap": {k: _avp_value(v) for k, v in ctx.to_cedar().items()}},
        entities={"entityList": entity_list},
    )
    reasons = tuple(p["policyId"] for p in resp.get("determiningPolicies", []))
    return Decision(allowed=resp["decision"] == "ALLOW", reasons=reasons, engine="avp")


def authorize(principal: Principal, action: str, resource_type: str, resource_id: str, ctx: Context) -> Decision:
    """Ask Cedar. Callers must write the decision to the audit log (store.write_audit)."""
    engine = os.environ.get("AUTHZ_ENGINE", "local")
    if engine == "avp":
        return _avp(principal, action, resource_type, resource_id, ctx)
    return _local(principal, action, resource_type, resource_id, ctx)
