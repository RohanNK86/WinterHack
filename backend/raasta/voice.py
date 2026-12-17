"""Phone calls that ring on Papa's Fire-Boltt (Twilio + Amazon Polly + Amazon Transcribe). Owner: Chaithanya.

Rohan's escalation code calls ONLY these functions. While VOICE_FAKE=true (default until gate G5)
they log and return a fake call sid, so escalation can be built and tested without Twilio.
"""

from __future__ import annotations

import logging
import os
import uuid

log = logging.getLogger("raasta.voice")


def _fake() -> bool:
    return os.environ.get("VOICE_FAKE", "true").lower() == "true"


def call_papa(elder_id: str, incident_id: str | None, flow: str) -> str:
    """flow: 'ask-papa' (daughter's greeting + Polly Hindi walk-home guidance) or 'saathi' (callback)."""
    if _fake():
        log.info("FAKE call_papa elder=%s incident=%s flow=%s", elder_id, incident_id, flow)
        return f"CA-fake-{uuid.uuid4().hex[:8]}"
    raise NotImplementedError("TODO(chaithanya)")


def call_responder(elder_id: str, incident_id: str, responder: dict, stage: str) -> str:
    """Polly Hindi/English message: who, where (place name), link to /rescue; press 1 = on my way."""
    if _fake():
        log.info("FAKE call_responder %s stage=%s incident=%s", responder.get("name"), stage, incident_id)
        return f"CA-fake-{uuid.uuid4().hex[:8]}"
    raise NotImplementedError("TODO(chaithanya)")
