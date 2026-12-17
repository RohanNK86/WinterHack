"""Memory Book facts (MEM#) and the question log (Q#). Owner: Chaithanya. Schema: CONTRACT.md section 3."""

from __future__ import annotations

import secrets
import time
from datetime import UTC, datetime, timedelta, timezone

from botocore.exceptions import ClientError

from raasta import store

QUESTION_TTL_DAYS = 90
IST = timezone(timedelta(hours=5, minutes=30))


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


def add_fact(elder_id: str, topic: str, fact_text: str, updated_by: str) -> str:
    fact_id = f"mem-{secrets.token_hex(4)}"
    store.table().put_item(
        Item={
            "PK": store.elder_pk(elder_id),
            "SK": f"MEM#{fact_id}",
            "fact_id": fact_id,
            "topic": topic,
            "fact_text": fact_text,
            "updated_by": updated_by,
            "updated_at": store.now_iso(),
        }
    )
    return fact_id


def delete_fact(elder_id: str, fact_id: str) -> bool:
    """False when there is no such fact."""
    try:
        store.table().delete_item(
            Key={"PK": store.elder_pk(elder_id), "SK": f"MEM#{fact_id}"}, ConditionExpression="attribute_exists(PK)"
        )
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
    return True


def _same_question(row: dict, topic: str, question: str) -> bool:
    """Same topic is the same worry, however he words it. "other" mixes topics, so there the words must match."""
    if row["topic"] != topic:
        return False
    return topic != "other" or row["question_text"].casefold().split() == question.casefold().split()


def asked_today(elder_id: str, topic: str, question: str) -> int:
    """How many times Papa has asked this since midnight in India."""
    today = datetime.now(IST).date()
    return sum(
        datetime.fromisoformat(row["SK"].removeprefix("Q#")).astimezone(IST).date() == today
        and _same_question(row, topic, question)
        for row in store.get_questions(elder_id)
    )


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
