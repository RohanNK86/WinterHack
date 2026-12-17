"""Memory Book facts (MEM#) and the question log (Q#). Owner: Chaithanya. Schema: CONTRACT.md section 3."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from raasta import store

QUESTION_TTL_DAYS = 90


def list_facts(elder_id: str) -> list[dict]:
    """All Memory Book facts, shaped like contracts/mocks/memory_list.json items."""
    return [
        {
            "fact_id": r["SK"].removeprefix("MEM#"),
            "topic": r["topic"],
            "fact_text": r["fact_text"],
            "updated_by": r.get("updated_by"),
            "updated_at": r.get("updated_at"),
        }
        for r in store.read_memory_book(elder_id)
    ]


def minutes_from_sunset(profile: dict | None, now: datetime) -> int | None:
    """Positive after sunset, negative before. None when the weather tick has not stored a sunset yet."""
    sunset = ((profile or {}).get("weather") or {}).get("sunset_utc")
    if not sunset:
        return None
    at = datetime.fromisoformat(sunset)
    if at.tzinfo is None:
        at = at.replace(tzinfo=UTC)
    return round((now - at).total_seconds() / 60)


def log_question(
    elder_id: str, question: str, topic: str, answer_fact_id: str | None, channel: str, profile: dict | None
) -> None:
    now = datetime.now(UTC)
    item = {
        "PK": store.elder_pk(elder_id),
        "SK": f"Q#{now.isoformat(timespec='microseconds')}",
        "question_text": question,
        "topic": topic,
        "answer_fact_id": answer_fact_id,
        "channel": channel,
        "ttl": int(time.time()) + QUESTION_TTL_DAYS * 86400,
    }
    minutes = minutes_from_sunset(profile, now)
    if minutes is not None:
        item["minutes_from_sunset"] = minutes
    store.table().put_item(Item=item)
