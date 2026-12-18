# Raasta contract (locked Day 1)

Everyone codes against this file and `contracts/mocks/`. **Change it only by PR, and tag every owner listed in the table.** If you need a new field, add it as optional so nobody breaks.

Base URL: `https://<api-id>.execute-api.ap-south-1.amazonaws.com` (Subhash posts the real value in `docs/STATUS.md` at gate **G2**). Local: `http://localhost:8002`.

## 1. HTTP API (API Gateway HTTP API → one FastAPI Lambda via Mangum)

| Method & path | Auth | Caller | Owner | Request → Response (mock file) |
|---|---|---|---|---|
| `POST /gps/ping` | HTTP Basic (device key, Secrets Manager) | OwnTracks on Papa's phone | Rohan | OwnTracks JSON `gps_ping.request.json` → `[]` (OwnTracks requires a JSON array). Forwards to Location Service `BatchUpdateDevicePosition`, updates risk budget, fires actions. |
| `POST /sim/ping` | none, throttled 5 rps, elder fixed to `papa-demo` | "Walk Papa" simulator | Rohan | `{lat, lon, tst}` → `gps_ping.sim.response.json`. Same code path as `/gps/ping`, different device id. |
| `GET /elder/status` | Cognito JWT | Family web | Rohan | → `elder_status.home.json` / `elder_status.alert.json`. Never contains coordinates. |
| `GET /elder/location` | Cognito JWT | Rescue map | Rohan (Cedar call: Chaithanya) | → `elder_location.live.json` (200) or `elder_location.forbidden.json` (403). Cedar `ReadLiveLocation`. Includes reverse-geocoded place (Location Places) and walking route home (Location Routes). |
| `POST /incident/respond` | Cognito JWT | Family / neighbour / guard | Rohan | `incident_respond.request.json` (`ACCEPT` \| `DECLINE`) → `{ok:true}`. Sends Step Functions task success with `outcome`. **Never closes an incident.** |
| `POST /incident/with-responder` | Cognito JWT | Responder at Papa's side | Rohan | `incident_with_responder.request.json` → `{ok, status:"WITH_RESPONDER"}` or 403. Cedar `MarkWithResponder` (≤ 50 m). Stops the ladder. |
| `POST /incident/admin-close` | Cognito JWT, group `familyadmin` | Family admin | Rohan | `incident_admin_close.request.json` → `{ok}` or 403. Cedar `CloseIncidentWithReason`; reason stored in audit. |
| `POST /saathi/ask` | device key or Cognito | Saathi PWA, Twilio callback flow | Chaithanya | `saathi_ask.request.json` → `saathi_ask.response.json`. Send exactly one of `text`, `audio_wav_base64` (what the PWA uses) or `audio_s3_key` (under `questions/<elder_id>/`). Audio is **16-bit mono PCM WAV, 8–48 kHz, ≤ 15 s** (Transcribe cannot read browser WebM). 422 `no_speech` / `invalid_audio`; 503 `llm_unavailable` / `stt_unavailable`. If only the voice fails: 200 with `audio_url: null` and optional `audio_error: "tts_unavailable"`; show `answer_text`. |
| `POST /saathi/callback` | device key | Saathi PWA "call me" button | Chaithanya | `{elder_id}` → `{ok, call_sid}`, or 503 `call_failed`. Twilio rings Papa's phone → answered on the watch. |
| `POST /twilio/voice/{flow}` | Twilio signature check | Twilio webhooks | Chaithanya | Returns TwiML. Flows: `ask-papa`, `saathi`, `responder`, and `status` (Twilio call status events). |
| `POST /push/subscribe` | device key | Saathi PWA (Papa) | Chaithanya | `{subscription: <PushSubscription JSON>, who?: "papa"}` → `{ok}`. Stored as `PUSH#papa#<hash>`. |
| `POST /push/subscribe/family` | Cognito JWT | Family, neighbour, guard web | Chaithanya | `{subscription}` → `{ok}`. Stored as `PUSH#<user>#<hash>`; the user comes from the login, never the body. Separate path because API Gateway does not check logins on `/push/subscribe`. |
| `GET /memory` · `POST /memory` · `DELETE /memory/{fact_id}` | Cognito JWT (family) | Family web | Chaithanya | → `memory_list.json`; POST `{topic, fact_text}` → `{ok, fact_id}`. Cedar `ReadMemoryBook` / `EditMemoryBook` (family only). |
| `POST /voice/greeting` | Cognito JWT (family) | Family web | Chaithanya | → `{upload_url}` presigned S3 PUT for the daughter's recorded greeting. PUT a WAV with header `Content-Type: audio/wav`. |
| `GET /reports/sundowning?week=YYYY-MM-DD` | Cognito JWT | Doctor view | Chaithanya | → `sundowning_report.json`. Family only (Cedar `ReadMemoryBook`). Seven days from `week`; default is this week's Monday. `peak_window_local` is `null` when there were no questions. |
| `GET /reports/walks?weeks=4&elder=papa` | Cognito JWT (family) | Doctor view | Subhash | → `walk_report.json`. Cedar `ReadMemoryBook` with audit. `weeks` (1–52) counts calendar weeks in IST, through the current week. `USE_MOCKS=true` serves the fixed four-week sample. |
| `GET /audit?limit=50` | Cognito JWT (familyadmin) | Family web | Rohan | → `{items:[{at, principal, action, decision, policy, reason}]}` |
| `GET /health` | none | Subhash / CI | Rohan | → `{ok, version, authz_engine, region}` |

**Web Push payload** (service worker `push` event, `event.data.json()`): `{"kind": "wrist_nudge" | "family_alert", "title", "body", "url"}`. `url` is a path on our web origin to open on tap. Subscribe with `applicationServerKey` = `vapid_public` from the `raasta/runtime` secret (public, safe in `NEXT_PUBLIC_VAPID_PUBLIC_KEY`).

Errors: `{"error": "CODE", "reason": "human sentence"}`. 403 bodies name the Cedar policy that decided.

The walk report returns `elder_id`, weekly aggregates in chronological order, up to five newest `recent_stops` from the latest report week, `flags`, `has_seeded_data`, and `disclaimer`. Weeks with no walks still appear. Their medians and maximum distance are `null`. Stop coordinates are rounded to three decimals, and `minutes_from_sunset` is `null` when sunset is unavailable for that day. The report never returns raw fixes or live location. Path pattern names describe deterministic GPS trace heuristics. [Martino-Saltzman et al.](https://pubmed.ncbi.nlm.nih.gov/1778493/)

## 2. Events

### Location Service → EventBridge (AWS-defined; we consume)
`source = aws.geo`, `detail-type = Location Geofence Event`, `detail.EventType = ENTER | EXIT`, `detail.GeofenceId = home | corridor`, `detail.DeviceId`, `detail.SampleTime`, `detail.Position = [lon, lat]`.
Handler: `raasta.handlers.geofence_event` (Rohan).

- `EXIT home` → start walk (`walk_started_at`), budget = 100.
- `ENTER home` → do **not** close yet: set `home_enter_pending_at`. Close only when the next ping ≥ 60 s later is still inside home (debounce). Then the handler (principal `System::"geofence-handler"`) asks Cedar `CloseIncident` with `proof_source = LOCATION_HOME_ENTER_CONFIRMED` and sends task success `{outcome:"HOME"}`.
- `EXIT/ENTER corridor` → `inside_corridor` flag.

### Raasta custom events (bus `raasta`)
| detail-type | detail | Producer | Consumer |
|---|---|---|---|
| `Raasta.RiskAction` | `{elder_id, action: NUDGE\|ASK_PAPA\|ESCALATE, budget, walk_id}` | risk engine in `/gps/ping` (Rohan) | NUDGE → push notification (Chaithanya); ASK_PAPA → starts the escalation state machine (Rohan) |
| `Raasta.IncidentClosed` | `{incident_id, closed_by, proof_source}` | geofence handler | Closure event; the handler also sends web push "Papa is home" directly to the incident's already-notified responders after saving closure. Cedar `NotifyFamily` requires GPS-confirmed home and `CLOSED`; denied or failed delivery is recorded without reopening the incident. |

### Step Functions `raasta-escalation` (Rohan)
Input `{incident_id, elder_id}`. Every stage is a `lambda:invoke.waitForTaskToken` on `escalation_notify` with `{stage, incident_id, token}`; the Lambda stores the token on the incident (`current_task_token`) and pages. Whoever resumes the run sends `SendTaskSuccess(token, {"outcome": ...})`:

| outcome | sent by | next |
|---|---|---|
| `HOME` | geofence handler (debounced ENTER) | `Closed` |
| `WITH_RESPONDER` | `/incident/with-responder` | `WaitWithResponder` (token task; ends on `HOME` or `ADMIN_CLOSED`) |
| `DECLINE` | `/incident/respond` | next stage |
| `ACCEPT` | `/incident/respond` | stay on stage, timeout extended once (responder is on the way) |
| *(timeout)* | Step Functions | next stage |

Stages: `ASK_PAPA` → `DAUGHTER` → `NEIGHBOUR` → `GUARD` → `EVERYONE` (repeats every 5 min until HOME). Papa answering the call is **logged, not an outcome**. Demo timeouts 45 s, real 180 s (`-c demo=true`).

## 3. DynamoDB `RaastaTable` (PK, SK; GSI1 = GSI1PK, GSI1SK)

| Entity | PK | SK | Attributes |
|---|---|---|---|
| Elder profile + live state | `ELDER#<id>` | `PROFILE` | `display_name, phone_e164? (Papa's phone; required for real calls), usual_walk_start_local? ("17:00"), prewalk_nudge_date?, home_geofence_id, corridor_geofence_id, usual_walk_min, risk_budget, walk_started_at, inside_home, inside_corridor, home_enter_pending_at, last_ping_at, battery_pct, last_lat, last_lon, weather{temp_c, visibility_m, sunset_utc}, nudge_sent, ask_sent, active_incident_id` |
| Responder | `ELDER#<id>` | `RESP#<order>#<user>` | `name, phone_e164, role (daughter\|son\|neighbour\|guard), cognito_sub` |
| Memory fact | `ELDER#<id>` | `MEM#<fact_id>` | `topic, fact_text, updated_by, updated_at` |
| Incident | `ELDER#<id>` | `INC#<incident_id>` | `status, stage, current_task_token, execution_arn, notified[], opened_at, closed_at, closed_by, proof_source, reason, timeline[]`; GSI1PK=`INC_STATUS#<status>` |
| Question log | `ELDER#<id>` | `Q#<iso_ts>` | `question_text, topic, minutes_from_sunset, answer_fact_id, channel`; TTL 90 d |
| Audit | `ELDER#<id>` | `AUDIT#<iso_ts>#<rand>` | `principal, action, resource, decision, policy_ids, engine, context_digest`; TTL 365 d |
| Push subscription | `ELDER#<id>` | `PUSH#<who>#<hash>` | `subscription, created_at` |
| Ping (raw) | `ELDER#<id>` | `PING#<iso_ts>` | `lat, lon, acc, batt`; TTL 7 d |
| Evening walk | `ELDER#<id>` | `WALK#<started_at ISO>` | `duration_min, distance_m, speed_m_per_min, corridor_fraction, is_usual_loop, stops[{start_at, duration_s, minutes_from_sunset, lat, lon}], max_distance_from_home_m, path_pattern, seeded?`; TTL 365 d. Stored after a confirmed return, using fixes from the home exit through the first home entry. |

## 4. Python interfaces between owners (already stubbed, fake mode by default)

| Module | Functions | Owner | Called by |
|---|---|---|---|
| `raasta.store` | `get_profile, update_profile, write_audit, get_walk_pings(elder_id, started_at, ended_at), put_walk(elder_id, walk_started_at, summary), get_walks(elder_id)` | Rohan | everyone |
| `raasta.authz` | `authorize(principal, action, resource_type, resource_id, Context)` | done (Chaithanya maintains) | everyone |
| `raasta.risk` | `drain_per_min, step, action_for` | done (Chaithanya maintains) | Rohan's `/gps/ping` |
| `raasta.walks` | `summarize_walk(pings, home, is_in_corridor, sunset), build_report(elder_id, rows, latest_week_start, weeks=4), record_walk(elder_id, started_at, ended_at)` | Subhash | geofence handler, API, weekly email |
| `raasta.voice` | `call_papa(elder_id, incident_id, flow)`, `call_responder(elder_id, incident_id, responder, stage)` | Chaithanya | Rohan's `escalation_notify` |
| `raasta.push` | `wrist_nudge(elder_id, text_hi)`, `family_alert(elder_id, user_ids, title, body, url)` | Chaithanya | Rohan's `/gps/ping` and `escalation_notify` |

`VOICE_FAKE=true` / `PUSH_FAKE=true` make voice and push log instead of calling out, so escalation can be finished before Twilio works. `papa-demo` never rings real phones, because `/sim/ping` needs no login, unless the `raasta/runtime` secret has `"demo_calls": true` (team tests only). Incident timeline events from calls: `PAPA_ANSWERED`, `PAPA_REPLIED`, `CALL_NOT_ANSWERED`.

## 5. Environment variables (set by CDK; local values in `backend/.env.example`)
`TABLE_NAME, TRACKER_NAME, GEOFENCE_COLLECTION, PLACE_INDEX, ROUTE_CALCULATOR, EVENT_BUS, STATE_MACHINE_ARN, AUDIO_BUCKET, SNS_TOPIC_ARN, SECRETS_ID, AVP_POLICY_STORE_ID, AUTHZ_ENGINE (local|avp), BEDROCK_MODEL_ID, BEDROCK_GUARDRAIL_ID, BEDROCK_GUARDRAIL_VERSION, POLLY_VOICE (Kajal), TRANSCRIBE_LANG (hi-IN), DEMO_MODE, PUBLIC_BASE_URL, VOICE_FAKE, PUSH_FAKE`

## 6. Identity mapping (used by `scripts/create_users.sh`)
Cedar `Responder` id = Cognito `cognito:username` from the JWT. Cedar roles = Cognito groups: `family` → `Role::"Family"`, `familyadmin` → `Role::"FamilyAdmin"`, `neighbour` → `Role::"Neighbour"`, `guard` → `Role::"Guard"`. Demo users: `priya` (family, familyadmin), `rohit` (family), `sharma-ji` (neighbour), `guard-1` (guard).

## 7. Latency metrics (read by `scripts/measure_latency.py`)
CloudWatch namespace **`Raasta`**, dimension `Service=raasta`, emitted as EMF log lines:

| Metric | Unit | Emitted by | Measures |
|---|---|---|---|
| `PingToBudgetMs` | Milliseconds | Rohan, `/gps/ping` + `/sim/ping` | request received → budget stored |
| `AskPapaToRingSeconds` | Seconds | Chaithanya, Twilio status callback `ringing` | `Raasta.RiskAction` ASK_PAPA time → Papa's phone (watch) ringing |
| `EscalationToResponderRingSeconds` | Seconds | Chaithanya, Twilio status callback | stage entered → responder's phone ringing |
| `HomeEnterToClosedSeconds` | Seconds | Rohan, geofence handler | Location Service ENTER `SampleTime` → incident closed (includes the 60 s debounce) |
