"""Raasta HTTP API: one FastAPI app, served on Lambda by Mangum behind API Gateway HTTP API.

Contract: contracts/CONTRACT.md. Every route returns the contract mock while USE_MOCKS=true.
Replace each `TODO(owner)` with the real implementation; keep the response shapes identical.

Run locally:  USE_MOCKS=true uvicorn raasta.api:app --reload --port 8002
"""

from __future__ import annotations

import os
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from raasta import mocks, rescue, sim, store

app = FastAPI(title="Raasta API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


def _mock_or_todo(name: str, owner: str):
    if mocks.use_mocks():
        return mocks.load(name)
    raise HTTPException(status_code=501, detail=f"TODO({owner}): not implemented yet")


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
def saathi_ask(body: dict):
    # TODO(chaithanya): Transcribe (if audio) -> Strands agent (Bedrock + Guardrail) -> Polly -> log question.
    return _mock_or_todo("saathi_ask.response", "chaithanya")


@app.post("/saathi/callback")
def saathi_callback(body: dict):
    # TODO(chaithanya): Twilio outbound call to Papa's phone with flow=saathi.
    return {"ok": True, "call_sid": "CA-mock"} if mocks.use_mocks() else _mock_or_todo("", "chaithanya")


@app.post("/twilio/voice/{flow}")
async def twilio_voice(flow: str, request: Request):
    # TODO(chaithanya): validate X-Twilio-Signature; return TwiML for ask-papa | saathi | responder.
    raise HTTPException(status_code=501, detail="TODO(chaithanya)")


@app.post("/push/subscribe")
def push_subscribe(body: dict):
    # TODO(chaithanya): store PUSH#<who>#<hash>; device key for papa, JWT for family.
    return {"ok": True} if mocks.use_mocks() else _mock_or_todo("", "chaithanya")


@app.get("/memory")
def memory_list():
    # TODO(chaithanya): query MEM# rows.
    return _mock_or_todo("memory_list", "chaithanya")


@app.post("/memory")
def memory_add(body: dict):
    # TODO(chaithanya): validate + put MEM# row.
    return {"ok": True, "fact_id": "mem-new"} if mocks.use_mocks() else _mock_or_todo("", "chaithanya")


@app.delete("/memory/{fact_id}")
def memory_delete(fact_id: str):
    return {"ok": True} if mocks.use_mocks() else _mock_or_todo("", "chaithanya")


@app.post("/voice/greeting")
def voice_greeting():
    # TODO(chaithanya): presigned S3 PUT for greetings/<elder>/daughter.mp3
    return (
        {"upload_url": "https://example.invalid/mock-upload"} if mocks.use_mocks() else _mock_or_todo("", "chaithanya")
    )


@app.get("/reports/sundowning")
def sundowning(week: str | None = None):
    # TODO(chaithanya): aggregate Q# rows by minutes_from_sunset (raasta.sundowning).
    return _mock_or_todo("sundowning_report", "chaithanya")


handler = Mangum(app, lifespan="off")
