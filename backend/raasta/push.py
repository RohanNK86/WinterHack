"""Web Push (VAPID) to Papa's Saathi PWA and to family browsers. Owner: Chaithanya.

Why web push for the wrist nudge: an Android notification from the installed PWA is mirrored to the
Fire-Boltt and vibrates, with no SMS sender-ID (DLT) registration needed in India.
While PUSH_FAKE=true (default until gate G5) it only logs.

Both senders raise PushError when someone was not reached, so callers can record DELIVERY_FAILED.
The service worker receives JSON: {"kind", "title", "body", "url"} (CONTRACT.md section 1).
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
from urllib.parse import urlsplit

from raasta import store

log = logging.getLogger("raasta.push")

PAPA = "papa"
# We POST to whatever endpoint a browser registers, so only real push services are accepted.
_PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com")
_PUSH_DOMAINS = (".push.apple.com", ".notify.windows.com")
_TIMEOUT_S = 4          # /gps/ping waits for the nudge
_MAX_DEVICES = 5        # newest first
_NUDGE_TTL_S = 600      # a late "andhera ho gaya" is worse than none
_ALERT_TTL_S = 3600


class PushError(RuntimeError):
    """Someone who should have been notified was not reached on any device."""


def _fake() -> bool:
    return os.environ.get("PUSH_FAKE", "true").lower() == "true"


def check_subscription(subscription: dict) -> dict:
    """Return only the fields we need, or raise ValueError."""
    endpoint = str(subscription.get("endpoint", ""))
    url = urlsplit(endpoint)
    host = url.hostname or ""
    if (
        url.scheme != "https"
        or url.port not in (None, 443)
        or url.username is not None
        or not (host in _PUSH_HOSTS or host.endswith(_PUSH_DOMAINS))
    ):
        raise ValueError("endpoint is not a known browser push service")
    keys = subscription.get("keys")
    if not isinstance(keys, dict):
        raise ValueError("keys are missing")
    for name, size in (("p256dh", 65), ("auth", 16)):
        raw = str(keys.get(name, "")).rstrip("=")
        if len(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))) != size:
            raise ValueError(f"keys.{name} is invalid")
    return {"endpoint": endpoint, "keys": {"p256dh": keys["p256dh"], "auth": keys["auth"]}}


def subscribe(elder_id: str, who: str, subscription: dict) -> None:
    digest = hashlib.sha256(subscription["endpoint"].encode()).hexdigest()[:16]
    store.table().put_item(
        Item={
            "PK": store.elder_pk(elder_id),
            "SK": f"PUSH#{who}#{digest}",
            "subscription": subscription,
            "created_at": store.now_iso(),
        }
    )


def _send(elder_id: str, who: str, payload: dict, ttl: int) -> None:
    """Deliver to every device of one person. Succeeds if any device accepts it."""
    from pywebpush import webpush

    from raasta.sim import runtime_secret  # sim imports this module

    devices = store.query_rows(elder_id, f"PUSH#{who}#")
    if not devices:
        raise PushError(f"{who} has not turned on notifications")
    devices.sort(key=lambda d: d["created_at"], reverse=True)
    secret = runtime_secret()
    delivered = 0
    for device in devices[:_MAX_DEVICES]:
        try:
            webpush(
                subscription_info=device["subscription"],
                data=json.dumps(payload, ensure_ascii=False),
                vapid_private_key=secret["vapid_private"],
                vapid_claims={"sub": secret["vapid_subject"]},
                headers={"Urgency": "high"},
                ttl=ttl,
                timeout=_TIMEOUT_S,
            )
            delivered += 1
        except Exception as e:  # noqa: BLE001  one dead device must not stop the others
            status = getattr(e, "status_code", None)
            # Never log the exception text: it can contain the device's private endpoint.
            log.warning("Push to %s failed: %s status=%s", who, type(e).__name__, status)
            if status in (404, 410):   # the browser dropped this subscription for good
                store.table().delete_item(Key={"PK": device["PK"], "SK": device["SK"]})
    if not delivered:
        raise PushError(f"No device of {who} accepted the notification")


def wrist_nudge(elder_id: str, text_hi: str) -> None:
    """Short Hindi line shown on the watch, e.g. 'Papa, andhera ho gaya hai. Ghar chaliye.'"""
    if _fake():
        log.info("FAKE wrist_nudge %s: %s", elder_id, text_hi)
        return
    _send(elder_id, PAPA, {"kind": "wrist_nudge", "title": "Saathi", "body": text_hi, "url": "/saathi"}, _NUDGE_TTL_S)


def family_alert(elder_id: str, user_ids: list[str], title: str, body: str, url: str) -> None:
    if _fake():
        log.info("FAKE family_alert %s -> %s: %s", elder_id, user_ids, title)
        return
    missed = []
    for user_id in user_ids:
        try:
            _send(elder_id, user_id, {"kind": "family_alert", "title": title, "body": body, "url": url}, _ALERT_TTL_S)
        except PushError as e:
            missed.append(str(e))
    if missed:
        raise PushError("; ".join(missed))
