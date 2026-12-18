"""Raasta HTTP API: one FastAPI app, served on Lambda by Mangum behind API Gateway HTTP API.

Contract: contracts/CONTRACT.md. Every route returns the contract mock while USE_MOCKS=true.
Replace each `TODO(owner)` with the real implementation; keep the response shapes identical.

Run locally:  USE_MOCKS=true uvicorn raasta.api:app --reload --port 8002
"""

from __future__ import annotations

import base64
import binascii
import logging
import os
from datetime import date, datetime
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from raasta import memory, mocks, push, rescue, sim, speech, store, sundowning, voice, walks

log = logging.getLogger("raasta.api")

app = FastAPI(title="Raasta API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def contract_error(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content=jsonable_encoder(
            exc.detail if isinstance(exc.detail, dict) else {"error": "REQUEST_FAILED", "reason": str(exc.detail)}
        ),
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422, content={"error": "INVALID_REQUEST", "reason": "Request fields are invalid"})


class IncidentResponse(BaseModel):
    incident_id: str = Field(min_length=1, max_length=128)
    action: Literal["ACCEPT", "DECLINE"]


class WithResponder(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    incident_id: str = Field(min_length=1, max_length=128)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class AdminClose(BaseModel):
    incident_id: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=2000)


class SaathiQuestion(BaseModel):
    elder_id: str = Field(default="papa", min_length=1, max_length=64)
    text: str | None = Field(default=None, max_length=500)
    audio_s3_key: str | None = Field(default=None, max_length=300)
    audio_wav_base64: str | None = Field(default=None, max_length=speech.MAX_WAV_BYTES * 4 // 3 + 4)
    channel: str = Field(default="PWA", pattern=r"^[A-Za-z_]{1,20}$")


class SaathiCallback(BaseModel):
    elder_id: str = "papa"


class PushSubscribe(BaseModel):
    subscription: dict
    who: str | None = None   # optional and never trusted: the login decides who this device belongs to

    @field_validator("subscription")
    @classmethod
    def known_push_service(cls, value):
        return push.check_subscription(value)


class MemoryFact(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    topic: str = Field(min_length=1, max_length=40)
    fact_text: str = Field(min_length=1, max_length=500)


@app.get("/health")
def health():
    return {
        "ok": True,
        "version": app.version,
        "authz_engine": os.environ.get("AUTHZ_ENGINE", "local"),
        "region": os.environ.get("AWS_REGION", "ap-south-1"),
        "mocks": mocks.use_mocks(),
    }


# ---------------------------------------------------------------- Rohan: GPS + incidents
@app.post("/gps/ping")
async def gps_ping(request: Request):
    if mocks.use_mocks():
        return []
    sim.device_auth(request.headers.get("authorization"))
    try:
        body = await request.json()
        ping = sim.Ping.model_validate(body) if body.get("_type", "location") == "location" else None
    except (ValueError, AttributeError, ValidationError) as exc:
        raise HTTPException(
            422, detail={"error": "INVALID_PING", "reason": "A valid OwnTracks location is required"}
        ) from exc
    if body.get("_type", "location") != "location":
        return []
    sim.ingest("papa", ping)
    return []


@app.post("/sim/ping")
async def sim_ping(body: sim.Ping):
    if mocks.use_mocks():
        return mocks.load("gps_ping.sim.response")
    return sim.ingest("papa-demo", body)


@app.get("/sim/status")
def sim_status():
    """Coordinate-free public status for the zero-login simulator."""
    if mocks.use_mocks():
        return {**mocks.load("elder_status.alert"), "elder_id": "papa-demo"}
    return rescue.status("papa-demo")


@app.get("/elder/status")
def elder_status(request: Request, state: str = "home", elder: str = "papa"):
    # The state query parameter selects fixtures only while mocks are enabled.
    if mocks.use_mocks():
        return mocks.load("elder_status.alert" if state == "alert" else "elder_status.home")
    if elder != "papa-demo":
        rescue.identity(request)
    return rescue.status(elder)


@app.get("/elder/location")
def elder_location(request: Request, state: str = "home", elder: str = "papa"):
    if mocks.use_mocks():
        if state != "alert":
            raise HTTPException(status_code=403, detail=mocks.load("elder_location.forbidden"))
        return mocks.load("elder_location.live")
    return rescue.location(elder, rescue.identity(request))


@app.post("/incident/respond")
def incident_respond(body: IncidentResponse, request: Request, elder: str = "papa"):
    return (
        {"ok": True}
        if mocks.use_mocks()
        else rescue.respond(elder, body.model_dump(), rescue.identity(request), body.action)
    )


@app.post("/incident/with-responder")
def incident_with_responder(body: WithResponder, request: Request, elder: str = "papa"):
    return (
        {"ok": True, "status": "WITH_RESPONDER"}
        if mocks.use_mocks()
        else rescue.respond(elder, body.model_dump(), rescue.identity(request), "WITH_RESPONDER")
    )


@app.post("/incident/admin-close")
def incident_admin_close(body: AdminClose, request: Request, elder: str = "papa"):
    return (
        {"ok": True}
        if mocks.use_mocks()
        else rescue.respond(elder, body.model_dump(), rescue.identity(request), "ADMIN_CLOSED")
    )


@app.get("/audit")
def audit(request: Request, limit: int = 50, elder: str = "papa"):
    if mocks.use_mocks():
        return {
            "items": [
                {
                    "at": "2026-12-17T17:41:10+05:30",
                    "principal": "Responder::priya",
                    "action": "ReadLiveLocation",
                    "decision": "DENY",
                    "policy": "no-location-at-home",
                    "reason": "Papa is home",
                }
            ]
        }
    principal = rescue.identity(request)
    if "FamilyAdmin" not in principal.roles:
        rescue.fail(403, "FORBIDDEN", "Family admin access is required", policy="familyadmin-only")
    if not 1 <= limit <= 200:
        rescue.fail(422, "INVALID_LIMIT", "Limit must be between 1 and 200")
    rows = store.query_rows(elder, "AUDIT#", limit=limit, reverse=True)
    return {
        "items": [
            {
                "at": r["SK"].split("#")[1],
                "principal": r["principal"],
                "action": r["action"],
                "decision": r["decision"],
                "policy": ",".join(r["policy_ids"]),
                "reason": r.get("reason", ""),
            }
            for r in rows
        ]
    }


# ---------------------------------------------------------------- Chaithanya: Saathi, voice, memory, report
@app.post("/saathi/ask")
def saathi_ask(body: SaathiQuestion, request: Request):
    if mocks.use_mocks():
        return mocks.load("saathi_ask.response")
    _saathi_caller(request, body.elder_id)
    question = _question_text(body)

    from raasta.agent import saathi  # Strands is slow to import; keep it out of /gps/ping cold starts

    result = saathi.ask(body.elder_id, question, body.channel)
    if "error" in result:
        raise HTTPException(503, detail=result)
    try:
        audio = {"audio_url": speech.url(speech.say(result["answer_text"]))}
    except Exception:  # the answer is still true and readable, so return it and say the voice failed
        log.exception("Polly could not speak the answer")
        audio = {"audio_url": None, "audio_error": "tts_unavailable"}
    return {**result, **audio}


def _saathi_caller(request: Request, elder_id: str) -> None:
    """Papa's phone (device key), or family through Cognito."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("basic "):
        sim.device_auth(header)
        if elder_id != "papa":
            rescue.fail(403, "FORBIDDEN", "This device belongs to another elder")
        return
    rescue.check(elder_id, rescue.identity(request), "ReadMemoryBook", "Elder", elder_id)


def _question_text(body: SaathiQuestion) -> str:
    text = (body.text or "").strip()
    if sum(map(bool, (text, body.audio_s3_key, body.audio_wav_base64))) != 1:
        rescue.fail(422, "INVALID_REQUEST", "Send exactly one of text, audio_wav_base64 or audio_s3_key")
    if text:
        return text
    try:
        if body.audio_s3_key:
            wav = speech.read_question(body.elder_id, body.audio_s3_key)
        else:
            wav = base64.b64decode(body.audio_wav_base64, validate=True)
        text = speech.transcribe(wav)
    except (speech.InvalidAudio, binascii.Error) as exc:
        log.warning("Recording rejected: %s", exc)   # Papa sees the reason, so it stays simple and in Hindi
        raise HTTPException(
            422, detail={"error": "invalid_audio", "reason": "Recording theek nahi aayi. Phir se boliye."}
        ) from exc
    except Exception as exc:
        log.exception("Transcribe failed")
        raise HTTPException(
            503, detail={"error": "stt_unavailable", "reason": "Awaaz abhi samajh nahi aa rahi. Thodi der mein poochiye."}
        ) from exc
    if not text:
        rescue.fail(422, "no_speech", "Awaaz saaf nahi aayi. Phir se boliye.")
    return text[:500]


@app.post("/saathi/callback")
def saathi_callback(body: SaathiCallback, request: Request):
    if mocks.use_mocks():
        return {"ok": True, "call_sid": "CA-mock"}
    sim.device_auth(request.headers.get("authorization"))
    if body.elder_id != "papa":
        rescue.fail(403, "FORBIDDEN", "This device belongs to another elder")
    try:
        return {"ok": True, "call_sid": voice.call_papa("papa", None, "saathi")}
    except voice.CallFailed as exc:
        log.error("Callback failed: %s", exc)
        raise HTTPException(
            503, detail={"error": "call_failed", "reason": "Call nahi lag paya. Thodi der baad phir dabaiye."}
        ) from exc


@app.post("/twilio/voice/{flow}")
async def twilio_voice(flow: str, request: Request):
    if flow not in voice.FLOWS:
        rescue.fail(404, "NOT_FOUND", "Unknown voice flow")
    body = await request.body()
    form = await run_in_threadpool(
        voice.signed_by_twilio, flow, request.url.query, body, request.headers.get("x-twilio-signature")
    )
    if form is None:
        rescue.fail(403, "FORBIDDEN", "Not signed by Twilio")
    twiml = await run_in_threadpool(voice.handle, flow, dict(request.query_params), form)
    return Response(twiml, media_type="application/xml")


@app.post("/push/subscribe")
def push_subscribe(body: PushSubscribe, request: Request):
    """Papa's phone only. API Gateway does not check logins on this path, so it cannot serve family."""
    if mocks.use_mocks():
        return {"ok": True}
    sim.device_auth(request.headers.get("authorization"))
    if body.who not in (None, push.PAPA):
        rescue.fail(403, "FORBIDDEN", "Family devices use /push/subscribe/family")
    push.subscribe("papa", push.PAPA, body.subscription)
    return {"ok": True}


@app.post("/push/subscribe/family")
def push_subscribe_family(body: PushSubscribe, request: Request, elder: str = "papa"):
    if mocks.use_mocks():
        return {"ok": True}
    principal = rescue.identity(request)
    if not principal.roles or principal.id == push.PAPA or "#" in principal.id:
        rescue.fail(403, "FORBIDDEN", "Only family, neighbours and guards can receive alerts")
    push.subscribe(elder, principal.id, body.subscription)
    return {"ok": True}


@app.get("/memory")
def memory_list(request: Request, elder: str = "papa"):
    if mocks.use_mocks():
        return mocks.load("memory_list")
    rescue.check(elder, rescue.identity(request), "ReadMemoryBook", "Elder", elder)
    return {"items": memory.list_facts(elder)}


@app.post("/memory")
def memory_add(body: MemoryFact, request: Request, elder: str = "papa"):
    if mocks.use_mocks():
        return {"ok": True, "fact_id": "mem-new"}
    principal = rescue.identity(request)
    rescue.check(elder, principal, "EditMemoryBook", "Elder", elder)
    return {"ok": True, "fact_id": memory.add_fact(elder, body.topic, body.fact_text, principal.id)}


@app.delete("/memory/{fact_id}")
def memory_delete(fact_id: str, request: Request, elder: str = "papa"):
    if mocks.use_mocks():
        return {"ok": True}
    rescue.check(elder, rescue.identity(request), "EditMemoryBook", "Elder", elder)
    if not memory.delete_fact(elder, fact_id):
        rescue.fail(404, "NOT_FOUND", "That fact is not in the Memory Book")
    return {"ok": True}


@app.post("/voice/greeting")
def voice_greeting(request: Request, elder: str = "papa"):
    if mocks.use_mocks():
        return {"upload_url": "https://example.invalid/mock-upload"}
    rescue.check(elder, rescue.identity(request), "EditMemoryBook", "Elder", elder)
    return {"upload_url": speech.greeting_upload_url(elder)}


@app.get("/reports/sundowning")
def sundowning_report(request: Request, week: date | None = None, elder: str = "papa"):
    if mocks.use_mocks():
        return mocks.load("sundowning_report")
    rescue.check(elder, rescue.identity(request), "ReadMemoryBook", "Elder", elder)
    return sundowning.report(elder, week or sundowning.monday(datetime.now(memory.IST).date()))


@app.get("/reports/walks")
def walk_report(request: Request, weeks: int = Query(4, ge=1, le=52), elder: str = "papa"):
    if mocks.use_mocks():
        return mocks.load("walk_report")
    rescue.check(elder, rescue.identity(request), "ReadMemoryBook", "Elder", elder)
    return walks.build_report(elder, store.get_walks(elder), sundowning.monday(datetime.now(memory.IST).date()), weeks)


handler = Mangum(app, lifespan="off")
