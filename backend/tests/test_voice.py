"""Twilio calls: real signature checks and real TwiML. Only Twilio's API, Polly, Transcribe and Location are fake."""

import base64
import io
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

import boto3
import pytest
import twilio.rest
from fastapi.testclient import TestClient
from moto import mock_aws
from twilio.request_validator import RequestValidator

from raasta import directions, rescue, sim, speech, store, voice
from raasta.agent import saathi
from raasta.api import app

BASE = "https://api.example.com"
TOKEN = "twilio-token"
DEVICE = {"Authorization": "Basic " + base64.b64encode(b"papa:device-key").decode()}
RECORDING = {"RecordingUrl": "https://api.twilio.com/2010-04-01/Recordings/RE1"}


@pytest.fixture
def world(monkeypatch):
    for k, v in {
        "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test", "AWS_DEFAULT_REGION": "ap-south-1",
        "AWS_REGION": "ap-south-1", "USE_MOCKS": "false", "AUTHZ_ENGINE": "local", "TABLE_NAME": "RaastaTable",
        "AUDIO_BUCKET": "audio", "VOICE_FAKE": "false", "PUBLIC_BASE_URL": BASE, "PLACE_INDEX": "p",
        "ROUTE_CALCULATOR": "r",
    }.items():
        monkeypatch.setenv(k, v)
    w = Mock(calls=Mock(), sfn=Mock(), location=Mock(), polly=Mock())
    w.calls.create.return_value.sid = "CA1"
    monkeypatch.setattr(twilio.rest, "Client", lambda *a, **k: Mock(calls=w.calls))
    w.location.search_place_index_for_position.return_value = {
        "Results": [{"Place": {"Label": "12, Aminabad Market, Lucknow, India"}}]}
    w.location.calculate_route.return_value = {"Summary": {"Distance": 0.43}}
    w.polly.synthesize_speech.side_effect = lambda **k: {"AudioStream": io.BytesIO(b"mp3")}
    real = boto3.client
    fakes = {"stepfunctions": w.sfn, "location": w.location, "polly": w.polly}
    monkeypatch.setattr(boto3, "client", lambda name, *a, **k: fakes.get(name) or real(name, *a, **k))
    with mock_aws():
        store.table.cache_clear()
        sim.runtime_secret.cache_clear()
        real("dynamodb").create_table(
            TableName="RaastaTable", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("PK", "SK")],
        )
        real("s3").create_bucket(Bucket="audio", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        w.secret = {"twilio_account_sid": "AC1", "twilio_auth_token": TOKEN, "twilio_from_number": "+15550000000",
                    "device_key": "device-key"}
        real("secretsmanager").create_secret(Name="raasta/runtime", SecretString=json.dumps(w.secret))
        for elder in ("papa", "papa-demo"):
            store.update_profile(elder, inside_home=False, inside_corridor=False, phone_e164="+910000000001",
                                 last_lat=26.84, last_lon=80.92, home_lat=26.88, home_lon=80.96,
                                 last_ping_at=datetime.now(UTC).isoformat())
            store.create_incident(elder, "inc-1")
            store.table().put_item(Item={
                "PK": f"ELDER#{elder}", "SK": "RESP#01#priya", "user_id": "priya", "name": "Priya",
                "role": "daughter", "phone_e164": "+910000000002"})
        store.set_task_token("papa", "inc-1", "token-1", "DAUGHTER")
        yield w
    store.table.cache_clear()
    sim.runtime_secret.cache_clear()


def twilio_posts(url, form=None, token=TOKEN):
    """Post exactly as Twilio would, signature included."""
    form = {"CallSid": "CA1", **(form or {})}
    headers = {"X-Twilio-Signature": RequestValidator(token).compute_signature(url, form)}
    return TestClient(app).post(url.removeprefix(BASE), data=form, headers=headers)


def said(world):
    return [c.kwargs["Text"] for c in world.polly.synthesize_speech.call_args_list]


def twiml(response):
    assert response.status_code == 200 and response.headers["content-type"].startswith("application/xml")
    return ET.fromstring(response.text)


def tags(root):
    return [e.tag for e in root]


def timeline(incident="inc-1"):
    return [(t["event"], t["detail"]) for t in store.get_incident("papa", incident)["timeline"]]


ASK = f"{BASE}/twilio/voice/ask-papa?elder=papa&incident=inc-1"
RESPONDER = f"{BASE}/twilio/voice/responder?elder=papa&incident=inc-1&user=priya"


# --- placing calls
def test_call_papa_rings_his_phone_with_signed_webhooks(world):
    assert voice.call_papa("papa", "inc-1", "ask-papa") == "CA1"
    call = world.calls.create.call_args.kwargs
    assert (call["to"], call["from_"], call["url"]) == ("+910000000001", "+15550000000", ASK)
    status = parse_qs(urlparse(call["status_callback"]).query)
    opened = datetime.fromisoformat(store.get_incident("papa", "inc-1")["opened_at"]).timestamp()
    assert float(status["since"][0]) == pytest.approx(opened, abs=0.1) and status["kind"] == ["ask-papa"]


def test_call_responder(world):
    responder = store.get_responders("papa")[0]
    assert voice.call_responder("papa", "inc-1", responder, "DAUGHTER") == "CA1"
    assert world.calls.create.call_args.kwargs["to"] == "+910000000002"
    assert world.calls.create.call_args.kwargs["url"] == RESPONDER


def test_public_simulator_cannot_ring_real_phones(world):
    responder = store.get_responders("papa-demo")[0]
    assert voice.call_papa("papa-demo", "inc-1", "ask-papa").startswith("CA-fake-")
    assert voice.call_responder("papa-demo", "inc-1", responder, "DAUGHTER").startswith("CA-fake-")
    world.calls.create.assert_not_called()
    boto3.client("secretsmanager").put_secret_value(
        SecretId="raasta/runtime", SecretString=json.dumps({**world.secret, "demo_calls": True}))
    sim.runtime_secret.cache_clear()
    assert voice.call_papa("papa-demo", "inc-1", "ask-papa") == "CA1"


def test_call_failures_are_clear_and_never_log_the_number(world, caplog):
    world.calls.create.side_effect = RuntimeError("cannot call +910000000001")
    with pytest.raises(voice.CallFailed) as e:
        voice.call_papa("papa", "inc-1", "ask-papa")
    assert "+91" not in str(e.value) + caplog.text
    store.update_profile("papa", phone_e164=None)
    with pytest.raises(voice.CallFailed, match="No phone number"):
        voice.call_papa("papa", "inc-1", "ask-papa")


def test_callback_route(world):
    api = TestClient(app)
    assert api.post("/saathi/callback", json={"elder_id": "papa"}).status_code == 401
    assert api.post("/saathi/callback", json={"elder_id": "other"}, headers=DEVICE).status_code == 403
    assert api.post("/saathi/callback", json={"elder_id": "papa"}, headers=DEVICE).json() == {"ok": True, "call_sid": "CA1"}
    world.calls.create.side_effect = RuntimeError
    r = api.post("/saathi/callback", json={"elder_id": "papa"}, headers=DEVICE)
    assert (r.status_code, r.json()["error"]) == (503, "call_failed")
    assert r.json()["reason"].startswith("Call nahi lag paya")


# --- webhook security
def test_only_twilio_can_call_the_webhooks(world):
    assert twilio_posts(ASK, token="wrong").status_code == 403
    assert TestClient(app).post(ASK.removeprefix(BASE)).status_code == 403
    form = {"CallSid": "CA1"}
    signature = {"X-Twilio-Signature": RequestValidator(TOKEN).compute_signature(RESPONDER, form)}
    tampered = RESPONDER.removeprefix(BASE).replace("priya", "guard-1")
    assert TestClient(app).post(tampered, data=form, headers=signature).status_code == 403
    assert twilio_posts(f"{BASE}/twilio/voice/nope").status_code == 404
    assert timeline() == []


# --- ask-papa
def test_papa_hears_his_daughter_then_where_he_is(world):
    boto3.client("s3").put_object(Bucket="audio", Key=speech.greeting_key("papa"), Body=b"wav")
    root = twiml(twilio_posts(ASK))
    assert tags(root) == ["Play", "Play", "Play", "Record", "Play"]
    assert "/greetings/papa/daughter.wav" in root[0].text
    assert said(world)[0] == (
        "Papa, aap Aminabad Market ke paas hain. Ghar yahan se 450 metre door hai. "
        "Jahan hain wahin ruk jaiye, kisi dukaan ke paas.")
    assert timeline() == [("PAPA_ANSWERED", "")]
    [audit] = store.query_rows("papa", "AUDIT#")
    assert (audit["principal"], audit["action"], audit["decision"]) == ("Agent::saathi", "GetDirectionsHome", "ALLOW")


def test_haan_theek_hoon_is_logged_and_closes_nothing(world, monkeypatch):
    monkeypatch.setattr(voice, "_recording", lambda url: b"wav")
    monkeypatch.setattr(speech, "transcribe", lambda wav: "हाँ ठीक हूँ")
    twiml(twilio_posts(ASK + "&step=reply", RECORDING))
    assert timeline() == [("PAPA_REPLIED", "हाँ ठीक हूँ")]
    incident = store.get_incident("papa", "inc-1")
    assert (incident["status"], incident["current_task_token"]) == ("ACTIVE_OUTSIDE_HOME", "token-1")
    assert world.sfn.mock_calls == []


def test_papa_is_never_met_with_silence(world):
    world.polly.synthesize_speech.side_effect = RuntimeError("polly down")
    world.location.search_place_index_for_position.side_effect = RuntimeError("location down")
    root = twiml(twilio_posts(ASK))
    assert root[0].tag == "Say" and root[0].text == directions.SAFE and root[0].get("language") == "hi-IN"
    root = twiml(twilio_posts(f"{BASE}/twilio/voice/ask-papa?elder=papa&incident=missing"))
    assert [e.text for e in root] == [directions.SAFE]


# --- directions
def test_old_gps_fix_is_not_used(world):
    store.update_profile("papa", last_ping_at=(datetime.now(UTC) - timedelta(minutes=6)).isoformat())
    assert directions.home_text("papa") == directions.SAFE
    world.location.search_place_index_for_position.assert_not_called()


def test_directions_at_home_and_on_his_usual_walk(world):
    store.update_profile("papa", inside_home=True)
    assert directions.home_text("papa") == "Papa, aap ghar par hi hain."
    store.update_profile("papa", inside_home=False, inside_corridor=True, active_incident_id=None)
    world.location.calculate_route.return_value = {"Summary": {"Distance": 1.23}}
    assert directions.home_text("papa").endswith("1.2 kilometre door hai. Apne roz ke raaste par chalte rahiye.")


# --- saathi conversation
def test_saathi_conversation_is_two_questions_long(world, monkeypatch):
    ask = Mock(return_value={"answer_text": "Papa, Priya 10 baje aayegi."})
    monkeypatch.setattr(saathi, "ask", ask)
    monkeypatch.setattr(voice, "_recording", lambda url: b"wav")
    monkeypatch.setattr(speech, "transcribe", lambda wav: "प्रिया कब आएगी?")
    monkeypatch.setattr(saathi, "roman_question", lambda text: "Priya kab aayegi?")
    url = f"{BASE}/twilio/voice/saathi?elder=papa"
    for _ in range(voice._SAATHI_TURNS):
        root = twiml(twilio_posts(url))
        heard = twiml(twilio_posts(root.find("Record").get("action"), RECORDING))
        assert tags(heard) == ["Play", "Redirect"]   # Papa hears a reply before any slow work starts
        words = twiml(twilio_posts(heard.find("Redirect").text))
        assert tags(words) == ["Play", "Redirect"]   # answers in its own request, inside Twilio's time limit
        url = words.find("Redirect").text
    end = twiml(twilio_posts(url))
    assert tags(end) == ["Play", "Play"]   # the answer, then goodbye; no third recording
    assert voice.BYE in said(world)
    ask.assert_called_with("papa", "प्रिया कब आएगी?", "CALL", spoken="Priya kab aayegi?")
    assert ask.call_count == 2


def test_papas_words_survive_a_gateway_that_re_encodes_the_url(world, monkeypatch):
    """Spaces and Hindi letters in a signed URL can be re-encoded on the way in, which would drop the call."""
    monkeypatch.setattr(voice, "_recording", lambda url: b"wav")
    monkeypatch.setattr(speech, "transcribe", lambda wav: "प्रिया कब आएगी? " * 30)
    monkeypatch.setattr(saathi, "roman_question", lambda text: "Priya kab aayegi?")
    root = twiml(twilio_posts(f"{BASE}/twilio/voice/saathi?elder=papa&step=words&turn=1&rec=RE1"))
    url = root.find("Redirect").text
    assert re.fullmatch(r"[\w=&-]+", urlparse(url).query, re.ASCII) and len(url) < 2000
    ask = Mock(return_value={"answer_text": "Papa, Priya 10 baje aayegi."})
    monkeypatch.setattr(saathi, "ask", ask)
    twiml(twilio_posts(url))
    assert ask.call_args.args[1] == ("प्रिया कब आएगी? " * 30)[:200]


def test_question_is_still_answered_if_romanizing_fails_first(world, monkeypatch):
    monkeypatch.setattr(voice, "_recording", lambda url: b"wav")
    monkeypatch.setattr(speech, "transcribe", lambda wav: "प्रिया कब आएगी?")
    monkeypatch.setattr(saathi, "roman_question", Mock(side_effect=RuntimeError))
    ask = Mock(return_value={"answer_text": "Papa, Priya 10 baje aayegi."})
    monkeypatch.setattr(saathi, "ask", ask)
    root = twiml(twilio_posts(f"{BASE}/twilio/voice/saathi?elder=papa&step=words&turn=1&rec=RE1"))
    twiml(twilio_posts(root.find("Redirect").text))
    ask.assert_called_once_with("papa", "प्रिया कब आएगी?", "CALL", spoken=None)


def test_unheard_question_is_asked_again_then_ends(world, monkeypatch):
    recording = Mock(side_effect=RuntimeError)
    monkeypatch.setattr(voice, "_recording", recording)
    url = f"{BASE}/twilio/voice/saathi?elder=papa&step=words&rec=RE1&turn="
    assert twiml(twilio_posts(url + "1")).find("Record") is not None
    recording.assert_called_once_with("https://api.twilio.com/2010-04-01/Accounts/AC1/Recordings/RE1")
    assert said(world)[0] == voice.NOT_HEARD
    assert twiml(twilio_posts(url + "2")).find("Record") is None


@pytest.mark.parametrize("failure", ["error", "slow", "crash"])
def test_saathi_failure_on_a_call_is_admitted_in_time(world, monkeypatch, failure):
    def ask(*args, **kwargs):
        if failure == "slow":
            time.sleep(1)
        if failure == "crash":
            raise RuntimeError
        return {"error": "llm_unavailable", "reason": "x"}

    monkeypatch.setattr(saathi, "ask", ask)
    monkeypatch.setattr(voice, "_ANSWER_LIMIT_S", 0.2)
    twiml(twilio_posts(f"{BASE}/twilio/voice/saathi?elder=papa&step=answer&turn=1&q=aGk"))
    assert said(world)[0] == voice.NO_ANSWER


# --- responder
def test_notified_responder_hears_the_place_and_can_accept(world):
    store.add_notified("papa", "inc-1", "priya")
    root = twiml(twilio_posts(RESPONDER))
    assert tags(root) == ["Gather", "Play"] and "Aminabad Market" in said(world)[0] and "112" in said(world)[0]
    twiml(twilio_posts(root.find("Gather").get("action"), {"Digits": "1"}))
    world.sfn.send_task_success.assert_called_once_with(taskToken="token-1", output='{"outcome": "ACCEPT"}')
    assert store.get_incident("papa", "inc-1")["status"] == "ACTIVE_OUTSIDE_HOME"
    assert said(world)[-1].startswith("Dhanyavaad")


def test_responder_not_yet_notified_hears_no_place_and_cannot_accept(world):
    twiml(twilio_posts(RESPONDER))
    assert "Aminabad" not in said(world)[0]
    twiml(twilio_posts(RESPONDER + "&step=key", {"Digits": "1"}))
    assert "darj nahi hua" in said(world)[-1]
    world.sfn.send_task_success.assert_not_called()


def test_press_one_waits_out_a_gps_update(world, monkeypatch):
    monkeypatch.setattr(voice.time, "sleep", lambda s: None)
    respond = Mock(side_effect=[rescue.HTTPException(409, detail={"error": "STATE_BUSY"}), {"ok": True}])
    monkeypatch.setattr(rescue, "respond", respond)
    twiml(twilio_posts(RESPONDER + "&step=key", {"Digits": "1"}))
    assert respond.call_count == 2 and said(world)[-1].startswith("Dhanyavaad")


# --- status callbacks
def test_ringing_emits_the_latency_metric(world, capsys):
    since = time.time() - 4
    url = f"{BASE}/twilio/voice/status?kind=ask-papa&since={since:.1f}&elder=papa&incident=inc-1"
    twiml(twilio_posts(url, {"CallStatus": "ringing"}))
    [line] = [json.loads(x) for x in capsys.readouterr().out.splitlines() if "_aws" in x]
    assert 3.5 < line["AskPapaToRingSeconds"] < 8 and line["Service"] == "raasta"
    assert line["_aws"]["CloudWatchMetrics"][0]["Namespace"] == "Raasta"


def test_unanswered_call_is_on_the_timeline(world):
    url = f"{BASE}/twilio/voice/status?kind=responder&since=1&elder=papa&incident=inc-1&user=priya"
    twiml(twilio_posts(url, {"CallStatus": "no-answer"}))
    twiml(twilio_posts(url, {"CallStatus": "completed"}))
    assert timeline() == [("CALL_NOT_ANSWERED", "priya")]


# --- recordings
def test_recording_waits_until_twilio_has_the_file(world, monkeypatch):
    replies = [Mock(status_code=404), Mock(status_code=200, content=b"wav")]
    get = Mock(side_effect=replies)
    monkeypatch.setattr(voice.httpx, "get", get)
    monkeypatch.setattr(voice.time, "sleep", lambda s: None)
    assert voice._recording(RECORDING["RecordingUrl"]) == b"wav"
    assert get.call_args.args[0].endswith("RE1.wav") and get.call_args.kwargs["auth"] == ("AC1", TOKEN)
    with pytest.raises(ValueError):
        voice._recording("https://evil.example/RE1")
