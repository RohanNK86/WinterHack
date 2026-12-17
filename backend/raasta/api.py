"""Raasta HTTP API: one FastAPI app, served on Lambda by Mangum behind API Gateway HTTP API.

Contract: contracts/CONTRACT.md. Every route returns the contract mock while USE_MOCKS=true.
Replace each `TODO(owner)` with the real implementation; keep the response shapes identical.

Run locally:  USE_MOCKS=true uvicorn raasta.api:app --reload --port 8002
"""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from raasta import mocks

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
    # TODO(rohan): verify Basic auth device key; parse OwnTracks payload; BatchUpdateDevicePosition;
    # update risk budget via raasta.risk; emit Raasta.RiskAction; store PING row. Must return [].
    return [] if mocks.use_mocks() else _mock_or_todo("gps_ping.response", "rohan")


@app.post("/sim/ping")
async def sim_ping(request: Request):
    # TODO(rohan): same path as /gps/ping with elder papa-demo / device sim.
    return _mock_or_todo("gps_ping.sim.response", "rohan")


@app.get("/elder/status")
def elder_status(state: str = "home"):
    # TODO(rohan): read PROFILE + active incident. `state` query param is mock-only (home|alert).
    return _mock_or_todo("elder_status.alert" if state == "alert" else "elder_status.home", "rohan")


@app.get("/elder/location")
def elder_location(state: str = "home"):
    # TODO(rohan): Cedar ReadLiveLocation (raasta.authz) -> 403 body or live position + place + route home.
    if mocks.use_mocks():
        if state != "alert":
            raise HTTPException(status_code=403, detail=mocks.load("elder_location.forbidden"))
        return mocks.load("elder_location.live")
    raise HTTPException(status_code=501, detail="TODO(rohan)")


@app.post("/incident/respond")
def incident_respond(body: dict):
    # TODO(rohan): SendTaskSuccess(current_task_token, {"outcome": ACCEPT|DECLINE}). Never closes.
    return {"ok": True} if mocks.use_mocks() else _mock_or_todo("", "rohan")


@app.post("/incident/with-responder")
def incident_with_responder(body: dict):
    # TODO(rohan): distance to Papa's last fix; Cedar MarkWithResponder; SendTaskSuccess WITH_RESPONDER.
    return {"ok": True, "status": "WITH_RESPONDER"} if mocks.use_mocks() else _mock_or_todo("", "rohan")


@app.post("/incident/admin-close")
def incident_admin_close(body: dict):
    # TODO(rohan): Cedar CloseIncidentWithReason; store reason in audit; SendTaskSuccess ADMIN_CLOSED.
    return {"ok": True} if mocks.use_mocks() else _mock_or_todo("", "rohan")


@app.get("/audit")
def audit(limit: int = 50):
    # TODO(rohan): query AUDIT# rows, newest first.
    if mocks.use_mocks():
        return {"items": [{"at": "2026-12-17T17:41:10+05:30", "principal": "Responder::priya", "action": "ReadLiveLocation",
                           "decision": "DENY", "policy": "no-location-at-home", "reason": "Papa is home"}]}
    raise HTTPException(status_code=501, detail="TODO(rohan)")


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
    return {"upload_url": "https://example.invalid/mock-upload"} if mocks.use_mocks() else _mock_or_todo("", "chaithanya")


@app.get("/reports/sundowning")
def sundowning(week: str | None = None):
    # TODO(chaithanya): aggregate Q# rows by minutes_from_sunset (raasta.sundowning).
    return _mock_or_todo("sundowning_report", "chaithanya")


handler = Mangum(app, lifespan="off")
