"""Saathi answers only from the Memory Book, whatever the model says. The model here is a script, not Bedrock."""

import json
from datetime import UTC, datetime, timedelta

import boto3
import pytest
from moto import mock_aws
from strands.models.model import Model

from raasta import memory, store
from raasta.agent import saathi
from raasta.authz import Decision

VISIT = "Priya Shanivaar (Saturday) subah 10 baje aayegi."
GOOD = "Papa, Priya Shanivaar ko subah 10 baje aayegi."


class FakeModel(Model):
    """Plays back turns: a str is a final answer, a tuple is (tool_name, input), an Exception is raised."""

    def __init__(self, *turns):
        self.turns = list(turns)
        self.seen = []

    def update_config(self, **config):
        pass

    def get_config(self):
        return {}

    def structured_output(self, *args, **kwargs):
        raise NotImplementedError

    async def stream(self, messages, tool_specs=None, system_prompt=None, **kwargs):
        self.seen.append([dict(m) for m in messages])
        turn = self.turns.pop(0)
        if isinstance(turn, Exception):
            raise turn
        yield {"messageStart": {"role": "assistant"}}
        if isinstance(turn, tuple):
            name, args = turn
            tool_use = {"name": name, "toolUseId": f"t{len(self.seen)}"}
            yield {"contentBlockStart": {"start": {"toolUse": tool_use}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(args)}}}}
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": turn}}}
        yield {"contentBlockStop": {}}
        yield {"messageStop": {"stopReason": "tool_use" if isinstance(turn, tuple) else "end_turn"}}


READ = ("read_memory_book", {})


def cite(fact_id, topic="family_visit"):
    return ("log_question", {"topic": topic, "fact_id": fact_id})


@pytest.fixture(autouse=True)
def table(monkeypatch):
    for k, v in {
        "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test", "AWS_DEFAULT_REGION": "ap-south-1",
        "TABLE_NAME": "RaastaTable", "AUTHZ_ENGINE": "local",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("BEDROCK_GUARDRAIL_ID", raising=False)
    with mock_aws():
        store.table.cache_clear()
        t = boto3.resource("dynamodb").create_table(
            TableName="RaastaTable", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("PK", "SK")],
        )
        sunset = datetime.now(UTC) - timedelta(minutes=30)
        t.put_item(Item={"PK": "ELDER#papa", "SK": "PROFILE", "inside_home": True,
                         "weather": {"sunset_utc": sunset.isoformat()}})
        for fact_id, topic, text in [("mem-visit-priya", "family_visit", VISIT),
                                     ("mem-meds-evening", "medicine", "Shaam ki dawai 8 baje, khaane ke baad.")]:
            t.put_item(Item={"PK": "ELDER#papa", "SK": f"MEM#{fact_id}", "topic": topic, "fact_text": text})
        # Another family's fact must never reach this elder.
        t.put_item(Item={"PK": "ELDER#other", "SK": "MEM#mem-x", "topic": "family_visit", "fact_text": "Secret"})
        yield t
        store.table.cache_clear()


def rows(table, prefix):
    return [i for i in table.scan()["Items"] if i["PK"] == "ELDER#papa" and i["SK"].startswith(prefix)]


def unknown(result):
    return result == {"answer_text": saathi.UNKNOWN, "grounded_fact_id": None, "grounded": False}


def test_answers_from_the_memory_book_and_logs_it(table):
    result = saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, cite("mem-visit-priya"), GOOD))
    assert result == {"answer_text": GOOD, "grounded_fact_id": "mem-visit-priya", "grounded": True}
    [q] = rows(table, "Q#")
    assert (q["question_text"], q["topic"], q["answer_fact_id"], q["channel"]) == (
        "Priya kab aayegi?", "family_visit", "mem-visit-priya", "PWA")
    assert 29 <= q["minutes_from_sunset"] <= 31


def test_every_tool_call_is_cedar_checked_and_audited(table):
    saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, cite("mem-visit-priya"), GOOD))
    audit = rows(table, "AUDIT#")
    assert {a["action"] for a in audit} == {"ReadMemoryBook", "LogQuestion"}
    assert all(a["principal"] == "Agent::saathi" and a["decision"] == "ALLOW" for a in audit)


def test_no_matching_fact_says_not_sure_and_logs(table):
    model = FakeModel(READ, cite("", "other"), saathi.UNKNOWN)
    assert unknown(saathi.ask("papa", "Mera chashma kahan hai?", model=model))
    [q] = rows(table, "Q#")
    assert q["answer_fact_id"] is None and q["topic"] == "other"


@pytest.mark.parametrize("turns", [
    pytest.param(["Papa, Priya kal aayegi."], id="answered without reading or citing"),
    pytest.param([READ, GOOD], id="read but did not cite"),
    pytest.param([READ, cite("mem-made-up"), GOOD], id="cited a fact that does not exist"),
    pytest.param([cite("mem-visit-priya"), GOOD], id="cited a fact it never read"),
    pytest.param([READ, cite("mem-visit-priya"), "Papa, Priya 11 baje aayegi."], id="changed the time"),
    pytest.param([READ, cite("mem-visit-priya"), "Papa, Priya ११ baje aayegi."], id="changed the time, Hindi digits"),
    pytest.param([READ, cite("mem-visit-priya"), "<thinking>hmm"], id="only leaked thinking"),
    pytest.param([READ] * 20, id="looped without answering"),
])
def test_model_misbehaviour_never_reaches_papa(table, turns):
    assert unknown(saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(*turns)))
    [q] = rows(table, "Q#")
    assert q["answer_fact_id"] is None


def test_thinking_is_not_spoken():
    model = FakeModel(READ, cite("mem-visit-priya"), f"<thinking>He asks at 5</thinking>\n{GOOD}")
    assert saathi.ask("papa", "Priya kab aayegi?", model=model)["answer_text"] == GOOD


def test_model_sees_only_this_elders_facts():
    model = FakeModel(READ, cite(""), saathi.UNKNOWN)
    saathi.ask("papa", "?", model=model)
    assert "mem-visit-priya" in str(model.seen[1]) and "Secret" not in str(model.seen)


def test_cedar_denial_hides_the_facts(table, monkeypatch):
    monkeypatch.setattr(saathi, "authorize", lambda *a: Decision(False, ("deny",), "local"))
    model = FakeModel(READ, cite("mem-visit-priya"), GOOD)
    assert unknown(saathi.ask("papa", "Priya kab aayegi?", model=model))
    assert VISIT not in str(model.seen)
    assert rows(table, "Q#") == []
    assert {a["decision"] for a in rows(table, "AUDIT#")} == {"DENY"}


@pytest.mark.parametrize("turns", [[RuntimeError("down")], [READ, RuntimeError("down")]])
def test_bedrock_failure_is_an_error_not_an_answer(table, turns):
    result = saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(*turns))
    assert result["error"] == "llm_unavailable" and "answer_text" not in result
    assert len(rows(table, "Q#")) == 1


def test_database_failure_is_raised_not_hidden_as_not_sure(monkeypatch):
    def boom(_):
        raise ConnectionError("dynamodb")

    monkeypatch.setattr(memory, "list_facts", boom)
    with pytest.raises(ConnectionError):
        saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, saathi.UNKNOWN))


def test_directions_home():
    text = "Seedha chaliye, phir 200 metre baad baayein."
    model = FakeModel(("get_directions_home", {}), cite("directions", "home"), f"Papa, {text}")
    result = saathi.ask("papa", "Ghar kaise jaun?", model=model, directions=lambda elder_id: text)
    assert result == {"answer_text": f"Papa, {text}", "grounded_fact_id": None, "grounded": True}


def test_directions_unavailable_are_never_invented():
    model = FakeModel(("get_directions_home", {}), cite("directions", "home"), "Papa, baayein mudiye.")
    assert unknown(saathi.ask("papa", "Ghar kaise jaun?", model=model))


@pytest.mark.parametrize("action,spoken", [("NONE", True), ("GUARDRAIL_INTERVENED", False)])
def test_guardrail_checks_the_answer_against_the_cited_fact(monkeypatch, action, spoken):
    calls = []

    class Client:
        def apply_guardrail(self, **kwargs):
            calls.append(kwargs)
            return {"action": action}

    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "gr-1")
    monkeypatch.setattr(saathi.boto3, "client", lambda *a, **k: Client())
    result = saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, cite("mem-visit-priya"), GOOD))
    assert result["grounded"] is spoken
    assert [c["text"]["text"] for c in calls[0]["content"]] == [VISIT, "Priya kab aayegi?", GOOD]


def test_real_bedrock_model_is_configured_with_the_guardrail(monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "global.amazon.nova-2-lite-v1:0")
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "gr-1")
    config = saathi._bedrock_model().get_config()
    assert (config["model_id"], config["guardrail_id"]) == ("global.amazon.nova-2-lite-v1:0", "gr-1")


@pytest.mark.parametrize("utc,expected", [
    ((2026, 12, 17, 11, 50), "Abhi shaam ke 5:20 baje hain. Aaj Guruvaar hai, 17 December 2026."),
    ((2026, 12, 17, 18, 35), "Abhi raat ke 12:05 baje hain. Aaj Shukravaar hai, 18 December 2026."),
    ((2026, 12, 20, 6, 30), "Abhi dopahar ke 12:00 baje hain. Aaj Ravivaar hai, 20 December 2026."),
])
def test_clock_is_indian_time(utc, expected):
    assert saathi.clock_text(datetime(*utc, tzinfo=UTC)) == expected


def test_time_comes_from_the_clock_not_the_model(table, monkeypatch):
    monkeypatch.setattr(saathi, "clock_text", lambda now: "Abhi shaam ke 5:20 baje hain.")

    def ask(answer):
        return saathi.ask("papa", "Abhi kitne baje hain?", model=FakeModel(READ, cite("clock", "time"), answer))

    right = "Papa, abhi shaam ke 5:20 baje hain."
    assert ask(right) == {"answer_text": right, "grounded_fact_id": None, "grounded": True}
    assert unknown(ask("Papa, abhi 7:45 baje hain."))
    assert rows(table, "Q#")[0]["topic"] == "time"
