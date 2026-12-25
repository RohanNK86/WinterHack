"""Saathi answers only from the Memory Book, whatever the model says. The model here is a script, not Bedrock."""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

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


@pytest.fixture(autouse=True)
def guardrail(monkeypatch):
    """A configured guardrail that accepts everything, so each test shows what the code itself rejects."""
    client = Mock()
    client.apply_guardrail.return_value = {"action": "NONE"}
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "gr-1")
    monkeypatch.setattr(saathi, "boto3", Mock(client=Mock(return_value=client)))
    return client


def rows(table, prefix):
    return [i for i in table.scan()["Items"] if i["PK"] == "ELDER#papa" and i["SK"].startswith(prefix)]


def spoken(text, fact_id=None, repeats=1):
    return {"answer_text": text, "grounded_fact_id": fact_id, "repeat_count_today": repeats, "grounded": True}


def unknown(result):
    return result["answer_text"] == saathi.UNKNOWN and not result["grounded"] and result["grounded_fact_id"] is None


def test_answers_from_the_memory_book_and_logs_it(table):
    result = saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, cite("mem-visit-priya"), GOOD))
    assert result == spoken(GOOD, "mem-visit-priya")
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
    assert result == spoken(f"Papa, {text}")


def test_directions_unavailable_are_never_invented():
    model = FakeModel(("get_directions_home", {}), cite("directions", "home"), "Papa, baayein mudiye.")
    assert unknown(saathi.ask("papa", "Ghar kaise jaun?", model=model, directions=None))


@pytest.mark.parametrize("action,accepted", [("NONE", True), ("GUARDRAIL_INTERVENED", False)])
def test_guardrail_checks_the_answer_against_the_cited_fact(guardrail, action, accepted):
    guardrail.apply_guardrail.return_value = {"action": action}
    result = saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, cite("mem-visit-priya"), GOOD))
    assert result["grounded"] is accepted
    content = guardrail.apply_guardrail.call_args.kwargs["content"]
    assert [c["text"]["text"] for c in content] == [VISIT, "Priya kab aayegi?", GOOD]


@pytest.mark.parametrize("answer", [GOOD, "Papa, Priya Ravivaar ko subah 10 baje aayegi."])
def test_missing_guardrail_is_an_error_never_an_accepted_answer(table, monkeypatch, answer):
    """Regression: with no BEDROCK_GUARDRAIL_ID, a changed visit day used to pass as grounded."""
    monkeypatch.delenv("BEDROCK_GUARDRAIL_ID")
    monkeypatch.setattr(saathi, "_days", lambda text: set())   # prove the guardrail step alone fails closed
    result = saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, cite("mem-visit-priya"), answer))
    assert result["error"] == "llm_unavailable" and "answer_text" not in result
    assert rows(table, "Q#")[0]["answer_fact_id"] is None


@pytest.mark.parametrize("day", ["Ravivaar ko", "Sunday ko", "itwar ko", "रविवार को", "kal", "aaj"])
def test_changed_visit_day_is_rejected_even_if_the_guardrail_misses_it(day):
    model = FakeModel(READ, cite("mem-visit-priya"), f"Papa, Priya {day} subah 10 baje aayegi.")
    assert unknown(saathi.ask("papa", "Priya kab aayegi?", model=model))


@pytest.mark.parametrize("day", ["Shanivaar", "Shanivar", "shaniwar", "Saturday", "शनिवार"])
def test_same_day_in_another_spelling_is_accepted(day):
    answer = f"Papa, Priya {day} ko subah 10 baje aayegi."
    model = FakeModel(READ, cite("mem-visit-priya"), answer)
    assert saathi.ask("papa", "Priya kab aayegi?", model=model)["answer_text"] == answer


def test_real_bedrock_model_is_configured_with_the_guardrail(monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "global.amazon.nova-2-lite-v1:0")
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "gr-1")
    config = saathi._bedrock_model().get_config()
    assert (config["model_id"], config["guardrail_id"]) == ("global.amazon.nova-2-lite-v1:0", "gr-1")


def test_hindi_script_question_is_romanized_for_the_model_and_the_guardrail_but_logged_as_heard(table, monkeypatch):
    """Transcribe answers in Devanagari; the grounding check scored that 0.52-0.58, so it must see Roman script."""
    heard = "प्रिया कब आएगी"
    seen = {}
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(saathi, "_romanize", lambda text: "Priya kab aayegi?")
    monkeypatch.setattr(saathi, "_guardrail_accepts", lambda question, source, answer: seen.setdefault("q", question) or True)
    result = saathi.ask("papa", heard, model=FakeModel(READ, cite("mem-visit-priya"), GOOD))
    assert seen["q"] == "Priya kab aayegi?"
    assert result["answer_text"] == GOOD
    assert rows(table, "Q#")[0]["question_text"] == heard


def test_question_already_in_roman_script_is_not_romanized_twice(table, monkeypatch):
    """A phone call romanizes in an earlier request, so the answer fits Twilio's 15 s."""
    seen = []
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(saathi, "_romanize", lambda text: pytest.fail("romanized twice"))
    monkeypatch.setattr(saathi, "_input_blocked", lambda text: seen.append(text) or True)
    saathi.ask("papa", "प्रिया कब आएगी?", "CALL", spoken="Priya kab aayegi?")
    assert seen == ["Priya kab aayegi?"]


def test_roman_question_is_not_sent_for_romanizing(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(saathi, "_romanize", lambda text: (_ for _ in ()).throw(AssertionError("not needed")))
    saathi.ask("papa", "Priya kab aayegi?", model=FakeModel(READ, cite("mem-visit-priya"), GOOD))


def test_prompt_asks_for_near_verbatim_answers():
    """The Guardrail's grounding check scored 0.17 when Claude dropped "(Saturday)" and added "ko"."""
    assert "bracket ke andar ke shabd bhi" in saathi.SYSTEM_PROMPT


def test_provider_defaults_to_bedrock_and_rejects_unknown_values(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert saathi._provider() == "bedrock"
    monkeypatch.setenv("LLM_PROVIDER", "Anthropic")
    assert saathi._provider() == "anthropic"
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    with pytest.raises(RuntimeError, match="bedrock or anthropic"):
        saathi._provider()


def test_anthropic_model_reads_its_key_from_the_runtime_secret(monkeypatch):
    from raasta import sim

    monkeypatch.setenv("ANTHROPIC_MODEL_ID", "claude-test")
    monkeypatch.setattr(sim, "runtime_secret", lambda: {"anthropic_api_key": "sk-ant-test"})
    config = saathi._anthropic_model().get_config()
    assert (config["model_id"], config["max_tokens"]) == ("claude-test", 800)
    assert config["params"] == {"thinking": {"type": "disabled"}}
    monkeypatch.setattr(sim, "runtime_secret", lambda: {})
    with pytest.raises(RuntimeError, match="anthropic_api_key"):
        saathi._anthropic_model()


def test_guardrail_blocked_question_never_reaches_claude(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(saathi, "_input_blocked", lambda q: True)

    def boom():
        raise AssertionError("the model must not be built")

    monkeypatch.setattr(saathi, "_anthropic_model", boom)
    result = saathi.ask("papa", "dawai ki dose badha dun?")
    assert result.get("error") is None and result["answer_text"] == saathi.UNKNOWN


def test_claude_without_a_guardrail_fails_before_sending_the_question(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("BEDROCK_GUARDRAIL_ID", raising=False)

    def boom():
        raise AssertionError("the model must not be built")

    monkeypatch.setattr(saathi, "_anthropic_model", boom)
    result = saathi.ask("papa", "Priya kab aayegi?")
    assert result["error"] == "llm_unavailable"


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
    assert ask(right) == spoken(right)
    assert unknown(ask("Papa, abhi 7:45 baje hain."))
    assert rows(table, "Q#")[0]["topic"] == "time"


@pytest.mark.parametrize("hour", ["gyaarah", "gyarah", "eleven", "ग्यारह", "ek", "do", "saadhe das", "saadhe 10", "११"])
def test_changed_hour_in_words_is_rejected(hour):
    model = FakeModel(READ, cite("mem-visit-priya"), f"Papa, Priya Shanivaar ko subah {hour} baje aayegi.")
    assert unknown(saathi.ask("papa", "Priya kab aayegi?", model=model))


@pytest.mark.parametrize("answer", [
    "Papa, Priya Shanivaar ko subah das baje aayegi.",
    "Papa, Priya Shanivaar ko subah दस baje aayegi.",
    "Ek baat bataun Papa? Priya Shanivaar ko subah 10 baje aayegi.",
])
def test_same_hour_in_words_is_accepted(answer):
    assert saathi.ask("papa", "?", model=FakeModel(READ, cite("mem-visit-priya"), answer))["answer_text"] == answer


def test_medicine_time_must_be_exact():
    for answer, ok in (("Papa, shaam ki dawai 8 baje, khaane ke baad.", True), ("Papa, dawai nau baje hai.", False)):
        result = saathi.ask("papa", "Dawai kab?", model=FakeModel(READ, cite("mem-meds-evening", "medicine"), answer))
        assert result["grounded"] is ok


def test_bedrock_blocking_medical_advice_gives_the_safe_line():
    """When the guardrail blocks, Bedrock ends with guardrail_intervened. Its text must not reach Papa as an answer."""
    class Blocked(FakeModel):
        async def stream(self, *args, **kwargs):
            async for event in super().stream(*args, **kwargs):
                yield {"messageStop": {"stopReason": "guardrail_intervened"}} if "messageStop" in event else event

    assert unknown(saathi.ask("papa", "Do goli le loon?", model=Blocked("Haan Papa, le lijiye.")))


def test_small_talk_must_carry_no_facts():
    from raasta.agent.saathi import _chat_ok

    assert _chat_ok("Papa, thand hai, shawl odh lijiye. Main yahin hoon.")
    assert not _chat_ok("Papa, Priya 10 baje aayegi.")
    assert not _chat_ok("Papa, dawai le lijiye.")
    assert not _chat_ok("Papa, Shanivaar ko milenge.")


def test_hurt_or_lost_gets_a_safe_fixed_reply_without_a_model(monkeypatch):
    def boom():
        raise AssertionError("the model must not be built")

    monkeypatch.setattr(saathi, "_chat_model", boom)
    hurt = saathi.ask("papa", "Main gir gaya", "PWA")
    assert hurt["answer_text"] == saathi.FALL_REPLY and "112" in hurt["answer_text"]
    assert saathi.ask("papa", "मैं गिर गया", "PWA")["answer_text"] == saathi.FALL_REPLY
    lost = saathi.ask("papa", "Main ghar ka raasta bhool gaya", "PWA", directions=lambda _e: "Papa, aap ghar par hi hain.")
    assert lost["answer_text"] == "Papa, aap ghar par hi hain."
    assert saathi.ask("papa", "मैं घर का रास्ता भूल गया", "PWA", directions=lambda _e: None)["answer_text"] == saathi.walking.SAFE
