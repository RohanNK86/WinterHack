"""Phone calls that ring on Papa's Fire-Boltt (Twilio + Amazon Polly + Amazon Transcribe). Owner: Chaithanya.

Rohan's escalation code calls ONLY call_papa and call_responder. While VOICE_FAKE=true (default until
gate G5) they log and return a fake call sid, so escalation can be built and tested without Twilio.

Twilio then asks POST /twilio/voice/{flow} what to say (handle() below). Each request is signed over its
full URL, so the query parameters we put there can be trusted. Twilio gives up after 15 s, so listening
and answering are separate requests. Nothing said on a call ever closes an incident.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from urllib.parse import parse_qsl, urlencode

import httpx
from fastapi import HTTPException
from twilio.request_validator import RequestValidator
from twilio.twiml.voice_response import Gather, VoiceResponse

from raasta import directions, speech, store
from raasta.authz import Principal

log = logging.getLogger("raasta.voice")

DEMO_ELDER = "papa-demo"
_ROLES = {"daughter": "Family", "son": "Family", "neighbour": "Neighbour", "guard": "Guard"}
_METRICS = {"ask-papa": "AskPapaToRingSeconds", "responder": "EscalationToResponderRingSeconds"}
_RING_S = 25          # stop before voicemail, and inside the 45 s demo stage
_SAATHI_TURNS = 2
_LISTEN_LIMIT_S = 9
_ROMANIZE_LIMIT_S = 4
_ANSWER_LIMIT_S = 12.5   # leaves time for Polly inside Twilio's 15 s

HELLO = "Namaste Papa, main Saathi hoon. Beep ke baad boliye."
MORE = "Aur kuch poochna hai, Papa? Beep ke baad boliye."
BYE = "Theek hai Papa. Apna khayal rakhiye."
THINKING = "Ek second, Papa."
LOOKING = "Haan Papa, main dekh raha hoon."
NOT_HEARD = "Papa, awaaz saaf nahi aayi. Phir se boliye."
NO_ANSWER = "Papa, abhi jawab nahi mil raha. Thodi der mein phir poochiye."
TELL_US = "Papa, aap theek hain? Beep ke baad boliye."
HEARD = f"Theek hai Papa. {directions.STAY}"


class CallFailed(RuntimeError):
    """The call could not be placed."""


def _fake() -> bool:
    return os.environ.get("VOICE_FAKE", "true").lower() == "true"


def _secret() -> dict:
    from raasta.sim import runtime_secret

    return runtime_secret()


def _simulated(elder_id: str) -> bool:
    """The public simulator needs no login, so it must not be able to ring real phones unless the team allows it."""
    return _fake() or (elder_id == DEMO_ELDER and _secret().get("demo_calls") is not True)


# ---------------------------------------------------------------- placing calls
def webhook(flow: str, **params) -> str:
    query = urlencode({k: v for k, v in params.items() if v not in (None, "")})
    return f"{os.environ['PUBLIC_BASE_URL'].rstrip('/')}/twilio/voice/{flow}?{query}"


def _dial(phone: str | None, flow: str, since: float, **params) -> str:
    from twilio.http.http_client import TwilioHttpClient
    from twilio.rest import Client

    if not phone:
        raise CallFailed(f"No phone number is saved for the {flow} call")
    secret = _secret()
    try:
        client = Client(
            secret["twilio_account_sid"], secret["twilio_auth_token"], http_client=TwilioHttpClient(timeout=8)
        )
        return client.calls.create(
            to=phone,
            from_=secret["twilio_from_number"],
            url=webhook(flow, **params),
            method="POST",
            status_callback=webhook("status", kind=flow, since=f"{since:.1f}", **params),
            status_callback_method="POST",
            status_callback_event=["ringing", "completed"],
            timeout=_RING_S,
        ).sid
    except Exception as e:
        # Twilio's error text includes the phone number, so keep only its code.
        log.error("Twilio call failed: flow=%s %s code=%s", flow, type(e).__name__, getattr(e, "code", None))
        raise CallFailed(f"Twilio could not place the {flow} call") from None


def call_papa(elder_id: str, incident_id: str | None, flow: str) -> str:
    """flow: 'ask-papa' (daughter's greeting + Polly Hindi walk-home guidance) or 'saathi' (callback)."""
    if _simulated(elder_id):
        log.info("FAKE call_papa elder=%s incident=%s flow=%s", elder_id, incident_id, flow)
        return f"CA-fake-{uuid.uuid4().hex[:8]}"
    since = time.time()
    if incident_id and (incident := store.get_incident(elder_id, incident_id)):
        since = datetime.fromisoformat(incident["opened_at"]).timestamp()   # the moment ASK_PAPA fired
    phone = (store.get_profile(elder_id) or {}).get("phone_e164")
    return _dial(phone, flow, since, elder=elder_id, incident=incident_id)


def call_responder(elder_id: str, incident_id: str, responder: dict, stage: str) -> str:
    """Polly Hindi/English message: who, where (place name), link to /rescue; press 1 = on my way."""
    if _simulated(elder_id):
        log.info("FAKE call_responder %s stage=%s incident=%s", responder.get("name"), stage, incident_id)
        return f"CA-fake-{uuid.uuid4().hex[:8]}"
    return _dial(
        responder.get("phone_e164"), "responder", time.time(),
        elder=elder_id, incident=incident_id, user=_user_id(responder),
    )


def _user_id(responder: dict) -> str:
    return responder.get("user_id") or responder["SK"].split("#")[-1]


# ---------------------------------------------------------------- Twilio webhooks
def signed_by_twilio(flow: str, raw_query: str, body: bytes, signature: str | None) -> dict | None:
    """The POST form if Twilio really sent this request, else None."""
    form = dict(parse_qsl(body.decode(), keep_blank_values=True))
    url = f"{os.environ['PUBLIC_BASE_URL'].rstrip('/')}/twilio/voice/{flow}" + (f"?{raw_query}" if raw_query else "")
    valid = RequestValidator(_secret()["twilio_auth_token"]).validate(url, form, signature or "")
    return form if valid else None


def handle(flow: str, query: dict, form: dict) -> str:
    """TwiML for one webhook. Never raises: an exception would play an English error message to Papa."""
    try:
        return str(FLOWS[flow](query, form))
    except Exception:
        log.exception("Voice flow %s failed", flow)
        response = VoiceResponse()
        _say(response, "Raasta mein dikkat hai. App dekhiye, ya 112 par call kijiye."
             if flow == "responder" else directions.SAFE)
        return str(response)


def _say(response, text: str) -> None:
    """Our cached Polly voice, or Twilio's own Hindi voice if Polly or S3 is down."""
    try:
        response.play(speech.url(speech.say(text)))
    except Exception:
        log.exception("Polly/S3 failed; using Twilio's voice")
        response.say(text, voice="Polly.Aditi", language="hi-IN")


def _record(response, flow: str, **params) -> None:
    response.record(action=webhook(flow, **params), method="POST", max_length=8, timeout=3, play_beep=True, trim="do-not-trim")


def _within(seconds: float, fn: Callable, *args):
    """Run fn, but stop waiting in time for Twilio's 15 s limit."""
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(fn, *args).result(timeout=seconds)
    finally:
        pool.shutdown(wait=False)


def _hear(recording_url: str) -> str:
    """What he said, or "" if it could not be understood."""
    try:
        return _within(_LISTEN_LIMIT_S, lambda: speech.transcribe(_recording(recording_url)))
    except Exception:
        log.exception("Could not hear the recording")
        return ""


def _recording(url: str) -> bytes:
    if not url.startswith("https://api.twilio.com/"):
        raise ValueError("Unexpected recording host")
    secret = _secret()
    auth = (secret["twilio_account_sid"], secret["twilio_auth_token"])
    for attempt in range(4):   # the file can appear a moment after the webhook
        reply = httpx.get(f"{url}.wav", auth=auth, timeout=4, follow_redirects=True)
        if reply.status_code != 404 or attempt == 3:
            break
        time.sleep(0.5)
    reply.raise_for_status()
    return reply.content


def _pack(text: str) -> str:
    """Words for a webhook URL. Twilio signs the exact URL and API Gateway may re-encode spaces or Hindi letters,
    which would break the signature, so only letters, digits, - and _ are used."""
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def _unpack(packed: str) -> str:
    return base64.urlsafe_b64decode(packed + "=" * (-len(packed) % 4)).decode()


def _ask_papa(query: dict, form: dict) -> VoiceResponse:
    from raasta.agent import saathi

    elder, incident = query["elder"], query.get("incident")
    response = VoiceResponse()
    if query.get("step") == "reply":
        words = _hear(form["RecordingUrl"])
        if incident:   # logged, never treated as proof that he is safe
            store.append_timeline(elder, incident, "PAPA_REPLIED", words or "(not understood)")
        _say(response, HEARD)
        return response
    if incident:
        store.append_timeline(elder, incident, "PAPA_ANSWERED")
    if speech.has_greeting(elder):
        response.play(speech.url(speech.greeting_key(elder)))
    _say(response, saathi.directions_home(elder) or directions.SAFE)
    _say(response, TELL_US)
    _record(response, "ask-papa", elder=elder, incident=incident, step="reply")
    _say(response, HEARD)   # reached only if he says nothing
    return response


def _saathi(query: dict, form: dict) -> VoiceResponse:
    """Greeting -> record -> heard (reply at once) -> words (Transcribe) -> answer (Saathi) -> record again.

    Each step is its own request with its own 15 s, and Papa hears something before every slow one.
    """
    elder, step, turn = query["elder"], query.get("step"), int(query.get("turn", 1))
    response = VoiceResponse()
    if step == "heard":
        _say(response, THINKING)
        recording = form["RecordingUrl"].rsplit("/", 1)[-1]
        response.redirect(webhook("saathi", elder=elder, step="words", turn=turn, rec=recording), method="POST")
        return response
    if step == "words":
        words = _hear(_recording_url(query["rec"]))[:200]
        if words:
            _say(response, LOOKING)
            response.redirect(
                webhook("saathi", elder=elder, step="answer", turn=turn, q=_pack(words), s=_pack(_roman(words))),
                method="POST",
            )
            return response
    if step:   # he has used this turn, whether or not we understood him
        turn += 1
        if step == "answer":
            _say(response, _answer(elder, _unpack(query["q"]), _unpack(query.get("s", ""))))
        if turn > _SAATHI_TURNS:
            _say(response, BYE)
            return response
        _say(response, MORE if step == "answer" else NOT_HEARD)
    else:
        _say(response, HELLO)
    _record(response, "saathi", elder=elder, step="heard", turn=turn)
    _say(response, BYE)   # reached only if he says nothing
    return response


def _recording_url(sid: str) -> str:
    if not re.fullmatch(r"RE\w+", sid):
        raise ValueError("Unexpected recording id")
    return f"https://api.twilio.com/2010-04-01/Accounts/{_secret()['twilio_account_sid']}/Recordings/{sid}"


def _roman(words: str) -> str:
    """Roman spelling of what he said, done here so the answer step has its full time. "" lets ask() do it."""
    try:
        from raasta.agent import saathi

        return _within(_ROMANIZE_LIMIT_S, saathi.roman_question, words)
    except Exception:
        log.exception("Could not romanize the question yet")
        return ""


def _answer(elder: str, question: str, spoken: str) -> str:
    from raasta.agent import saathi

    started = time.monotonic()
    try:
        result = _within(_ANSWER_LIMIT_S, lambda: saathi.ask(elder, question, "CALL", spoken=spoken or None))
        log.info("Saathi answered a call in %.1f s", time.monotonic() - started)
    except Exception:
        log.exception("Saathi failed on a call after %.1f s", time.monotonic() - started)
        return NO_ANSWER
    return result.get("answer_text", NO_ANSWER)


def _responder(query: dict, form: dict) -> VoiceResponse:
    elder, incident_id, user = query["elder"], query["incident"], query["user"]
    responder = next(r for r in store.get_responders(elder) if _user_id(r) == user)
    principal = Principal("Responder", user, (_ROLES[responder["role"]],))
    response = VoiceResponse()
    if query.get("step") == "key":
        if form.get("Digits") == "1":
            _say(response, _accept(elder, incident_id, principal))
            return response
        _say(response, "Galat button.")
    place = _place_for(elder, incident_id, principal)
    gather = Gather(num_digits=1, timeout=8, method="POST",
                    action=webhook("responder", elder=elder, incident=incident_id, user=user, step="key"))
    _say(gather, f"Namaste {responder['name']}. Yeh Raasta se zaroori call hai. Papa ghar nahi pahunche hain. "
         + (f"Woh {place} ke paas hain. " if place else "")
         + "Map ke liye Raasta app kholiye. Aap ja rahe hain to ek dabaiye. Khatra ho to 112 par call kijiye.")
    response.append(gather)
    _say(response, "Koi button nahi daba. Raasta app dekhiye.")
    return response


def _place_for(elder: str, incident_id: str, principal: Principal) -> str | None:
    """The place name is his location, so Cedar decides whether this responder may hear it."""
    from raasta import rescue

    try:
        rescue.check(elder, principal, "ReadLiveLocation", "Elder", elder, store.get_incident(elder, incident_id))
        return directions.place_name(store.get_profile(elder))
    except HTTPException:
        return None
    except Exception:
        log.exception("No place name for the responder call")
        return None


def _accept(elder: str, incident_id: str, principal: Principal) -> str:
    from raasta import rescue

    for attempt in range(3):
        try:
            rescue.respond(elder, {"incident_id": incident_id}, principal, "ACCEPT")
            return "Dhanyavaad. Papa ke paas pahunch kar app mein I'm with Papa dabaiye."
        except HTTPException as e:
            # Two short-lived states: a GPS update holds the lock, or the next stage is still starting.
            if e.detail.get("error") not in ("STATE_BUSY", "STAGE_PENDING") or attempt == 2:
                log.warning("Press 1 was not accepted: %s", e.detail.get("error"))
                break
            time.sleep(1)
    return "Aapka jawab darj nahi hua. Kripya Raasta app mein dekhiye."


def _status(query: dict, form: dict) -> VoiceResponse:
    """Twilio's ringing/completed events: the latency metric, and calls nobody picked up."""
    status, kind = form.get("CallStatus"), query.get("kind")
    if status == "ringing" and kind in _METRICS:
        _metric(_METRICS[kind], max(0.0, time.time() - float(query["since"])))
    elif status in ("busy", "no-answer", "failed", "canceled") and query.get("incident"):
        store.append_timeline(query["elder"], query["incident"], "CALL_NOT_ANSWERED", query.get("user", "papa"))
    return VoiceResponse()


def _metric(name: str, seconds: float) -> None:
    """CloudWatch embedded metric: must be a bare JSON line on stdout (CONTRACT.md section 7)."""
    print(json.dumps({
        "_aws": {
            "Timestamp": int(datetime.now(UTC).timestamp() * 1000),
            "CloudWatchMetrics": [
                {"Namespace": "Raasta", "Dimensions": [["Service"]], "Metrics": [{"Name": name, "Unit": "Seconds"}]}
            ],
        },
        "Service": "raasta",
        name: round(seconds, 2),
    }), flush=True)


FLOWS = {"ask-papa": _ask_papa, "saathi": _saathi, "responder": _responder, "status": _status}
