"""Web Push (VAPID) to Papa's Saathi PWA and to family browsers. Owner: Chaithanya.

Why web push for the wrist nudge: an Android notification from the installed PWA is mirrored to the
Fire-Boltt and vibrates, with no SMS sender-ID (DLT) registration needed in India.
While PUSH_FAKE=true (default until gate G5) it only logs.
"""

from __future__ import annotations

import logging
import os

log = logging.getLogger("raasta.push")


def _fake() -> bool:
    return os.environ.get("PUSH_FAKE", "true").lower() == "true"


def wrist_nudge(elder_id: str, text_hi: str) -> None:
    """Short Hindi line shown on the watch, e.g. 'Papa, andhera ho gaya hai. Ghar chaliye.'"""
    if _fake():
        log.info("FAKE wrist_nudge %s: %s", elder_id, text_hi)
        return
    raise NotImplementedError("TODO(chaithanya)")


def family_alert(elder_id: str, user_ids: list[str], title: str, body: str, url: str) -> None:
    if _fake():
        log.info("FAKE family_alert %s -> %s: %s", elder_id, user_ids, title)
        return
    raise NotImplementedError("TODO(chaithanya)")
