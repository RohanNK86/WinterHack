"""C2 routes: Memory Book, /saathi/ask with voice in and out, greeting upload."""

import base64
import io
import json
import wave
from datetime import datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from raasta import authz, memory, rescue, sim, speech, store
from raasta.agent import saathi
from raasta.api import app

PRIYA = authz.Principal("Responder", "priya", ("Family",))
GUARD = authz.Principal("Responder", "guard-1", ("Guard",))
DEVICE = {"Authorization": "Basic " + base64.b64encode(b"papa:device-key").decode()}
ANSWER = {"answer_text": "Papa, Priya 10 baje aayegi.", "grounded_fact_id": "m", "repeat_count_today": 1, "grounded": True}


def wav(seconds=1.0, rate=16000, channels=1, width=2):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(b"\0" * int(seconds * rate) * channels * width)
    return out.getvalue()


def b64(data):
    return base64.b64encode(data).decode()


@pytest.fixture
def api(monkeypatch):
    for k, v in {
        "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test", "AWS_DEFAULT_REGION": "ap-south-1",
        "AWS_REGION": "ap-south-1", "USE_MOCKS": "false", "AUTHZ_ENGINE": "local", "TABLE_NAME": "RaastaTable",
        "AUDIO_BUCKET": "raasta-audio",
    }.items():
        monkeypatch.setenv(k, v)
    with mock_aws():
        store.table.cache_clear()
        sim.runtime_secret.cache_clear()
        boto3.client("dynamodb").create_table(
            TableName="RaastaTable", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("PK", "SK")],
        )
        boto3.client("s3").create_bucket(
            Bucket="raasta-audio", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        boto3.client("secretsmanager").create_secret(
            Name="raasta/runtime", SecretString=json.dumps({"device_key": "device-key"}))
        store.update_profile("papa", display_name="Papa", inside_home=True)
        yield TestClient(app)
    store.table.cache_clear()
    sim.runtime_secret.cache_clear()


@pytest.fixture
def as_user(monkeypatch):
    return lambda principal: monkeypatch.setattr(rescue, "identity", lambda request: principal)


@pytest.fixture
def agent(monkeypatch):
    fake = Mock(return_value=dict(ANSWER))
    monkeypatch.setattr(saathi, "ask", fake)
    return fake


@pytest.fixture
def polly(monkeypatch):
    client = Mock()
    client.synthesize_speech.side_effect = lambda **k: {"AudioStream": io.BytesIO(b"mp3")}
    real = boto3.client
    monkeypatch.setattr(boto3, "client", lambda name, *a, **k: client if name == "polly" else real(name, *a, **k))
    return client


# --- Memory Book
def test_family_adds_lists_and_deletes_a_fact(api, as_user):
    as_user(PRIYA)
    fact = {"topic": "family_visit", "fact_text": "  Priya Shanivaar subah 10 baje aayegi. "}
    fact_id = api.post("/memory", json=fact).json()["fact_id"]
    [item] = api.get("/memory").json()["items"]
    assert set(item) == {"fact_id", "topic", "fact_text", "updated_by", "updated_at"}
    assert (item["fact_id"], item["fact_text"], item["updated_by"]) == (fact_id, fact["fact_text"].strip(), "priya")
    assert api.delete(f"/memory/{fact_id}").json() == {"ok": True}
    assert api.get("/memory").json() == {"items": []}
    assert api.delete(f"/memory/{fact_id}").status_code == 404


def test_memory_and_greeting_need_family(api, as_user):
    calls = [("get", "/memory", None), ("post", "/memory", {"topic": "home", "fact_text": "x"}),
             ("delete", "/memory/m", None), ("post", "/voice/greeting", None)]
    for method, path, body in calls:
        assert api.request(method, path, json=body).status_code == 401
    as_user(GUARD)
    for method, path, body in calls:
        assert api.request(method, path, json=body).status_code == 403
    denied = store.query_rows("papa", "AUDIT#")
    assert len(denied) == 4 and {r["decision"] for r in denied} == {"DENY"}


def test_blank_fact_rejected(api, as_user):
    as_user(PRIYA)
    assert api.post("/memory", json={"topic": "home", "fact_text": "  "}).status_code == 422


def test_greeting_upload_is_a_signed_regional_put(api, as_user):
    as_user(PRIYA)
    url = urlparse(api.post("/voice/greeting").json()["upload_url"])
    assert url.netloc == "raasta-audio.s3.ap-south-1.amazonaws.com"
    assert url.path == "/greetings/papa/daughter.wav"
    assert "content-type" in parse_qs(url.query)["X-Amz-SignedHeaders"][0]


# --- /saathi/ask
def test_text_question_is_answered_aloud_and_cached(api, agent, polly):
    for _ in range(2):
        r = api.post("/saathi/ask", json={"text": " Priya kab aayegi? "}, headers=DEVICE)
        assert r.status_code == 200
    agent.assert_called_with("papa", "Priya kab aayegi?", "PWA")
    body = r.json()
    assert {k: body[k] for k in ANSWER} == ANSWER
    assert body["audio_url"].startswith("https://raasta-audio.s3.ap-south-1.amazonaws.com/saathi/")
    assert polly.synthesize_speech.call_count == 1
    assert polly.synthesize_speech.call_args.kwargs["Engine"] == "neural"


def test_spoken_question(api, agent, polly, monkeypatch):
    heard = Mock(return_value="प्रिया कब आएगी?")
    monkeypatch.setattr(speech, "transcribe", heard)
    assert api.post("/saathi/ask", json={"audio_wav_base64": b64(wav())}, headers=DEVICE).status_code == 200
    boto3.client("s3").put_object(Bucket="raasta-audio", Key="questions/papa/q.wav", Body=wav())
    assert api.post("/saathi/ask", json={"audio_s3_key": "questions/papa/q.wav"}, headers=DEVICE).status_code == 200
    assert [c.args[0] for c in heard.call_args_list] == [wav(), wav()]
    agent.assert_called_with("papa", "प्रिया कब आएगी?", "PWA")


@pytest.mark.parametrize("body,code", [
    ({}, "INVALID_REQUEST"),
    ({"text": "hi", "audio_wav_base64": "AA=="}, "INVALID_REQUEST"),
    ({"audio_wav_base64": "not base64!"}, "invalid_audio"),
    ({"audio_wav_base64": b64(b"webm bytes")}, "invalid_audio"),
    ({"audio_wav_base64": b64(wav(16, rate=8000))}, "invalid_audio"),
    ({"audio_wav_base64": b64(wav(channels=2))}, "invalid_audio"),
    ({"audio_wav_base64": b64(wav(0))}, "invalid_audio"),
    ({"audio_s3_key": "greetings/papa/daughter.wav"}, "invalid_audio"),
    ({"audio_s3_key": "questions/papa/missing.wav"}, "invalid_audio"),
])
def test_bad_questions_are_rejected(api, agent, body, code):
    r = api.post("/saathi/ask", json=body, headers=DEVICE)
    assert (r.status_code, r.json()["error"]) == (422, code)
    if code == "invalid_audio":
        assert r.json()["reason"] == "Recording theek nahi aayi. Phir se boliye."
    agent.assert_not_called()


def test_ask_needs_papas_phone_or_family(api, agent, polly, as_user):
    q = {"text": "?"}
    bad = {"Authorization": "Basic " + base64.b64encode(b"papa:wrong").decode()}
    assert api.post("/saathi/ask", json=q).status_code == 401
    assert api.post("/saathi/ask", json=q, headers=bad).status_code == 401
    assert api.post("/saathi/ask", json={**q, "elder_id": "other"}, headers=DEVICE).status_code == 403
    as_user(GUARD)
    assert api.post("/saathi/ask", json=q).status_code == 403
    agent.assert_not_called()
    as_user(PRIYA)
    assert api.post("/saathi/ask", json=q).status_code == 200


def test_each_failure_has_its_own_clear_error(api, agent, polly, monkeypatch):
    def ask(**body):
        r = api.post("/saathi/ask", json=body, headers=DEVICE)
        return r.status_code, r.json()

    monkeypatch.setattr(speech, "transcribe", Mock(return_value=""))
    assert ask(audio_wav_base64=b64(wav()))[1]["error"] == "no_speech"
    monkeypatch.setattr(speech, "transcribe", Mock(side_effect=TimeoutError))
    status, body = ask(audio_wav_base64=b64(wav()))
    assert (status, body["error"]) == (503, "stt_unavailable")
    polly.synthesize_speech.side_effect = RuntimeError("polly down")
    status, body = ask(text="?")
    assert status == 200 and body["answer_text"] == ANSWER["answer_text"]
    assert (body["audio_url"], body["audio_error"]) == (None, "tts_unavailable")
    agent.return_value = {"error": "llm_unavailable", "reason": "x"}
    status, body = ask(text="?")
    assert (status, body["error"]) == (503, "llm_unavailable")


# --- repeat count
def test_repeat_count_is_per_topic_per_indian_day(api, monkeypatch):
    class Clock(datetime):
        at = datetime.fromisoformat("2026-12-17T23:50:00+05:30")

        @classmethod
        def now(cls, tz=None):
            return cls.at.astimezone(tz)

    monkeypatch.setattr(memory, "datetime", Clock)

    def ask(question, topic):
        memory.log_question("papa", question, topic, None, "PWA", None)
        Clock.at += timedelta(seconds=1)
        return memory.asked_today("papa", topic, question)

    assert ask("Priya kab aayegi?", "family_visit") == 1
    assert ask("Beti kab aa rahi hai?", "family_visit") == 2
    assert ask("Chashma kahan hai?", "other") == 1
    assert ask("TV ka remote?", "other") == 1
    assert ask("chashma  kahan hai?", "other") == 2
    Clock.at += timedelta(minutes=15)   # past midnight in India, still the same UTC day
    assert ask("Priya kab aayegi?", "family_visit") == 1


# --- Transcribe streaming
def test_transcribe_sends_all_audio_and_joins_final_results(monkeypatch):
    import amazon_transcribe.client as sdk
    from amazon_transcribe.model import Alternative, Result, Transcript, TranscriptEvent

    sent, opened = [], {}

    def event(text, partial):
        result = Result(is_partial=partial, alternatives=[Alternative(transcript=text, items=[], entities=[])])
        return TranscriptEvent(Transcript(results=[result]))

    class Input:
        async def send_audio_event(self, audio_chunk):
            sent.append(audio_chunk)

        async def end_stream(self):
            sent.append(None)

    async def output():
        for e in (event("प्रिया", True), event("प्रिया कब", False), event("आएगी", False)):
            yield e

    class Client:
        def __init__(self, region):
            pass

        async def start_stream_transcription(self, **kwargs):
            opened.update(kwargs)
            return Mock(input_stream=Input(), output_stream=output())

    monkeypatch.setattr(sdk, "TranscribeStreamingClient", Client)
    assert speech.transcribe(wav(1, rate=8000)) == "प्रिया कब आएगी"
    assert opened == {"language_code": "hi-IN", "media_sample_rate_hz": 8000, "media_encoding": "pcm"}
    assert sent[-1] is None and b"".join(sent[:-1]) == b"\0" * 16000


def test_fact_added_by_family_is_what_saathi_answers_with(api, as_user, polly, monkeypatch):
    """Real routes and agent code end to end; only the model, the guardrail and Polly are fake."""
    from test_saathi import READ, FakeModel, cite

    as_user(PRIYA)
    fact = {"topic": "family_visit", "fact_text": "Priya Shanivaar subah 10 baje aayegi."}
    fact_id = api.post("/memory", json=fact).json()["fact_id"]
    answer = "Papa, Priya Shanivaar ko subah 10 baje aayegi."
    monkeypatch.setattr(saathi, "_bedrock_model", lambda: FakeModel(READ, cite(fact_id), answer))

    def ask():
        return api.post("/saathi/ask", json={"text": "Priya kab aayegi?"}, headers=DEVICE)

    monkeypatch.delenv("BEDROCK_GUARDRAIL_ID", raising=False)
    assert (ask().status_code, ask().json()["error"]) == (503, "llm_unavailable")
    monkeypatch.setattr(saathi, "_guardrail_accepts", lambda *a: True)
    third, fourth = ask().json(), ask().json()
    assert (third["answer_text"], third["grounded_fact_id"], third["grounded"]) == (answer, fact_id, True)
    assert fourth["repeat_count_today"] == third["repeat_count_today"] + 1
