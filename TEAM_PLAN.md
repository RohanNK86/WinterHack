# Raasta: team plan

**Team:** Rohan · Subhash · Chaithanya · Sinchana
**Deadline:** Sunday Dec 20, submit by **10 PM IST** (form closes at midnight)
**Repo:** https://github.com/RohanNK86/WinterHack

Read in this order: this file → [`docs/BLUEPRINT_v2.md`](docs/BLUEPRINT_v2.md) (what and why) → [`contracts/CONTRACT.md`](contracts/CONTRACT.md) (the API everyone codes against) → [`docs/STATUS.md`](docs/STATUS.md) (gate board).

---

## 0. Start here (everyone, first 30 minutes)

1. **Student verification** on AWS Builder Center (mandatory, 2 min). Tell Subhash when done.
2. Install: Python 3.12, Node 20+, Git, Claude Code. Sinchana also: Android phone with Chrome.
3. Clone and run the tests:
   ```bash
   git clone https://github.com/RohanNK86/WinterHack.git raasta && cd raasta
   cd backend && python3.12 -m venv .venv && source .venv/bin/activate
   pip install -r requirements-dev.txt && cp .env.example .env && pytest -q     # 46 passed
   ```
4. Create your branch: `git checkout -b <yourname>/start`.
5. Open Claude Code in the repo root and paste **your kickoff prompt** (below). Your agent reads `CLAUDE.md` automatically, which tells it the wait/notify rules.

### What is already built (by Claude, Thursday)

| Done | Where | Tests |
|---|---|---|
| Fixed blueprint v2 (14 fixes from v1) | `docs/BLUEPRINT_v2.md` | |
| API contract, events, DynamoDB schema, interfaces | `contracts/CONTRACT.md` | |
| Mock JSON for every route | `contracts/mocks/` | |
| Mock API server (every route serves mocks) | `backend/raasta/api.py` | `test_api_mocks.py` |
| Winter Risk Budget engine | `backend/raasta/risk.py` | `test_risk_budget.py` (15) |
| 10 Cedar policies + schema, local (cedarpy) and AWS (Verified Permissions) engines | `policies/`, `backend/raasta/authz.py` | `test_safety.py` (26), `test_safety_code.py` |
| Interfaces with fake mode: store, voice, push | `backend/raasta/{store,voice,push}.py` | |
| Step Functions escalation ladder (15 states) | `infra/statemachine/escalation.asl.json` | |
| CDK stack: 87 resources, synthesizes cleanly | `infra/` | `cdk synth` |
| Lambda build script (no Docker) | `scripts/build_lambda.sh` | |
| CI (tests on every PR) | `.github/workflows/ci.yml` | |

---

## 1. Who does what

| Person | Role | Share | Owns (only edit these unless agreed) |
|---|---|---|---|
| **Rohan** | Backend core + escalation | ~30% | `backend/raasta/{api.py (Rohan routes), store.py, sim.py}`, `backend/raasta/handlers/{geofence_event,escalation_notify}.py`, `infra/`, `scripts/seed_demo.py` |
| **Chaithanya** | Voice, Saathi agent, intelligence | ~28% | `backend/raasta/{voice,push,memory,sundowning,weather}.py`, `backend/raasta/agent/`, `backend/raasta/handlers/{weather_tick,weekly_report}.py`, `api.py` (Chaithanya routes), `policies/`, `risk.py` |
| **Sinchana** | Web, Saathi PWA, phone, video | ~27% | `web/`, `phone/`, `docs/architecture.*`, `video/` |
| **Subhash** | AWS accounts, deploy, ops, submission | ~15% (least code) | `docs/STATUS.md` (gate board), `docs/measured-latency.md`, `README.md`, `.github/`, `scripts/{check_aws,make_secret,deploy,create_users}.sh`, `scripts/measure_latency.py` (all already written); deploys `infra/` |

`api.py` is shared: Rohan edits the routes marked `TODO(rohan)`, Chaithanya the ones marked `TODO(chaithanya)`. Keep edits inside your own route functions to avoid merge conflicts.

## 2. Dependency map: who waits for whom

```
G0 scaffold (Subhash) ──► everyone starts in parallel on mocks / fake mode / moto
G1 accounts (Subhash) ──► C1 real Bedrock, C3 real Twilio calls
G2 first deploy (Subhash) ──► S1 real Cognito login, R7/C3 public webhook URL, G3
G3 seed (Rohan writes, Subhash runs) ──► R7 live GPS test, S3 simulator on AWS
G4 GPS real (Rohan) ──┐
G5 voice+push (Chaithanya) ──┴──► G6 escalation end to end (Rohan)
G7 Saathi real (Chaithanya) ──► S4 PWA on live API
G4 + G6 + G7 ──► G8 web on live API (Sinchana) ──► G9 live URL (Subhash + Sinchana) ──► G10 shoot ──► G11 submit
```

Nobody is ever idle: every task that "needs Gx" has a **meanwhile** task that runs on mocks, moto or fake mode.

### The wait message (agents say this to their human)

> ⏸ **Now wait for _<owner>_ to finish _<Gx: name>_ before continuing _<task id>_. Meanwhile I'll do _<meanwhile task>_.**

And when a gate is done:

> ✅ **G<n> done. Tell _<names>_ to pull `main`.**

Post both in the team chat too.

## 3. Schedule

| When (IST) | Rohan | Chaithanya | Sinchana | Subhash |
|---|---|---|---|---|
| **Thu** eve | R1 store · R2 GPS ingest (moto) · R4 seed script | C1 Saathi agent (fake model) · C2 memory + /saathi/ask | S1 web scaffold on mocks · S5 OwnTracks guide | U1 push repo · U2 checks → **G1** · U3 secrets/Twilio · U4 deploy → **G2** |
| **Fri** AM | R3 geofence handler · R5 status/location | C3 Twilio voice (after G1+G2) · C4 web push | S2 routes on mocks · S4 Saathi PWA | run seed → **G3** · CI green |
| **Fri** PM | → **G4** · R6 escalation (fake voice) | → **G5** · C5 weather + sundowning | S3 simulator · S2 login on Cognito | redeploys on request, dashboard |
| **Fri** night | R7 e2e on AWS → **G6** | → **G7** | flip routes to live API as gates land | latency script |
| **Sat** to 3 PM | bugs, audit view | bugs, Hindi prompt polish | → **G8** · architecture diagram | Amplify → **G9** (feature freeze 3 PM) |
| **Sat** 5:30 PM | dusk shoot: walker | dusk shoot: watch close-ups | dusk shoot: camera | **G10** latency numbers |
| **Sun** | README sections | README sections | edit video < 3 min | README final, submit → **G11** by 10 PM |

---

## 4. Rohan: backend core + escalation (~30%)

**Kickoff prompt (paste into Claude Code):**
```text
I'm Rohan. I own backend core and escalation for Raasta. Read CLAUDE.md, TEAM_PLAN.md section 4,
docs/BLUEPRINT_v2.md and contracts/CONTRACT.md. Work through my tasks R1→R7 in order, one PR per task
on branch rohan/<task>. For each task: write tests first with moto, implement, run `pytest -q`, then
summarise what changed. Before any task marked "needs Gx", git pull and check docs/STATUS.md; if the
gate isn't ✅, tell me the exact wait message from CLAUDE.md and do the "meanwhile" task. When I finish
a gate I own, tick it in docs/STATUS.md and tell me who to notify. Start with R1.
```

| ID | Task | Needs | Meanwhile (if blocked) |
|---|---|---|---|
| R1 | `store.py`: helpers for responders, incidents (create, get active, set token, append timeline, set status, add notified), pings (TTL 7 d), memory/question reads for others. moto tests. | G0 | — |
| R2 | `/gps/ping` + `/sim/ping` (new `sim.py` shared path): Basic-auth device key (Secrets Manager, cached), OwnTracks payload, `BatchUpdateDevicePosition`, store ping, battery, signal-lost logic, budget update via `raasta.risk`, `push.wrist_nudge` at NUDGE, create incident + put `Raasta.RiskAction` (`ASK_PAPA`) once per walk. Must return `[]` for OwnTracks. | G0 | — |
| R3 | `handlers/geofence_event.py`: EXIT/ENTER for `home` and `corridor`; 60 s home debounce (confirm on next ping in `/gps/ping` too); Cedar `CloseIncident` as `System::"geofence-handler"`; `SendTaskSuccess {"outcome":"HOME"}`; `Raasta.IncidentClosed`. | G0 | — |
| R4 | `scripts/seed_demo.py`: geofences (`home` ~60 m polygon, `corridor` ~40 m buffer around his usual loop) for `papa` (Lucknow, Mahanagar) and `papa-demo` (our campus: **ask Sinchana for the campus loop coordinates**), PROFILE rows, responders (priya, sharma-ji, guard-1 with real team phone numbers from Subhash), Memory Book facts from `contracts/mocks/memory_list.json`. Idempotent. Hand to Subhash to run → **G3**. | G0 | — |
| R5 | `/elder/status`, `/elder/location` (Cedar `ReadLiveLocation`; Places reverse geocode; Routes walking route home; 403 body names the policy), `/audit`. Every Cedar decision → `store.write_audit`. | G0 | — |
| R6 | `handlers/escalation_notify.py` (store token, timeline, Cedar `NotifyFamily`, `voice.call_papa` / `voice.call_responder`, `push.family_alert`) + `/incident/respond`, `/incident/with-responder` (distance ≤ 50 m), `/incident/admin-close`. Works with `VOICE_FAKE=true`. | G0 (real calls: **G5**) | build + test in fake mode |
| R7 | Deploy-and-test on AWS with `useMocks=false`: run `/sim/ping` walk, watch Step Functions in the console, fix. Tick **G4** (after R2, R3, R5 live) and **G6** (after R6 live with real voice). | **G2, G3** (G6 also **G5**) | more moto tests for edge cases: phone dies mid-walk, ENTER flapping, two responders tap at once |

**Prompts for each task** (use if you start a fresh session):
- R2: `Implement R2 from TEAM_PLAN.md. Accept both OwnTracks JSON and the simulator's {lat,lon,tst}. Use raasta.risk for the budget (don't change its numbers). Emit Raasta.RiskAction on the raasta bus exactly as in CONTRACT.md section 2. Emit the EMF metric PingToBudgetMs (CONTRACT.md section 7). Tests with moto for: normal walk never alerts, off-route at night escalates within 6 sim-minutes, OwnTracks gets []. Then open a PR.`
- R3: `Implement R3. The home ENTER must be debounced: store home_enter_pending_at; confirm only when a ping >= 60 s later is still inside home (check with BatchEvaluateGeofences or the tracker's last position). Only this module may use HOME_ENTER_CONFIRMED. Emit the EMF metric HomeEnterToClosedSeconds (CONTRACT.md section 7). Test flapping ENTER/EXIT does not close an incident.`
- R6: `Implement R6. Each stage stores $$.Task.Token on the incident as current_task_token. /incident/respond sends {"outcome": ACCEPT|DECLINE}; /incident/with-responder computes haversine distance between the responder's lat/lon and Papa's last fix, asks Cedar MarkWithResponder with responder_distance_m, then sends {"outcome":"WITH_RESPONDER"}. None of these routes may ever close an incident. Keep VOICE_FAKE/PUSH_FAKE working.`
- R7: `G2 and G3 are done. Build with scripts/build_lambda.sh, ask Subhash to deploy with -c useMocks=false, then drive /sim/ping with the lost-at-dusk walk and verify every stage in Step Functions and the audit rows. List anything broken with the fix.`

---

## 5. Chaithanya: voice, Saathi agent, intelligence (~28%)

**Kickoff prompt:**
```text
I'm Chaithanya. I own voice calls, web push, the Saathi agent, weather and the sundowning report for
Raasta. Read CLAUDE.md, TEAM_PLAN.md section 5, docs/BLUEPRINT_v2.md and contracts/CONTRACT.md. Work
through C1→C6, one PR per task on branch chaithanya/<task>. Keep the function signatures in
raasta/voice.py and raasta/push.py unchanged (Rohan calls them) and keep their fake mode working.
Before any task marked "needs Gx", git pull and check docs/STATUS.md; if the gate isn't ✅, tell me the
exact wait message from CLAUDE.md and do the "meanwhile" task. Start with C1.
```

| ID | Task | Needs | Meanwhile (if blocked) |
|---|---|---|---|
| C1 | `agent/saathi.py`: Strands agent on Bedrock (`BEDROCK_MODEL_ID`, guardrail `BEDROCK_GUARDRAIL_ID`), Hindi/Hinglish system prompt, tools `read_memory_book`, `get_directions_home`, `log_question`, each Cedar-checked as `Agent::"saathi"` + audited. Unknown → "Pakka nahi pata, Priya se poochte hain." Tests with a fake model. | G0 (real Bedrock: **G1**) | fake-model tests; prompt + Hindi phrasing |
| C2 | `memory.py` + routes `/memory` CRUD, `/saathi/ask` (text, or audio from S3 → Transcribe streaming `hi-IN`), Polly Kajal answer → S3 → presigned URL, question log with `minutes_from_sunset`, `repeat_count_today`. `/voice/greeting` presigned PUT. | G0 | — |
| C3 | `voice.py` real (Twilio Python SDK, creds from Secrets Manager): `call_papa` (flow `ask-papa`: play daughter's greeting from S3, then Polly guidance with place + route from Rohan's `/elder/location` logic; `saathi`: `<Record>` 8 s → Transcribe → agent → `<Play>`, loop twice), `call_responder` (press 1 = on my way → `/incident/respond` ACCEPT). `/twilio/voice/{flow}` with `X-Twilio-Signature` validation. `/saathi/callback`. | **G1** (Twilio upgraded), **G2** (public URL) | TwiML unit tests with Twilio's validator; record Polly lines; C4 |
| C4 | `push.py` real (pywebpush, VAPID keys in Secrets Manager): `wrist_nudge`, `family_alert`, `/push/subscribe`. Coordinate the service worker payload with Sinchana. Tick **G5** after C3 + C4 work on the real watch. | G0 (watch test: **G2**) | — |
| C5 | `weather.py` + `handlers/weather_tick.py` (Open-Meteo: temp, visibility, sunset; pre-walk nudge 15 min before usual walk; low-battery nudge) and `sundowning.py` + `/reports/sundowning` + `handlers/weekly_report.py` (numbers from code, a 3-line summary from Bedrock, SES email). | G0 | — |
| C6 | Own `policies/` and `risk.py`: add a policy test for every new rule anyone asks for; keep `test_safety.py` green. Tick **G7** when C1, C2, C5 are live. | **G2** for G7 | more tests: Hindi edge cases, guardrail blocks medical advice |

**Prompts:**
- C1: `Implement C1. Use the Strands Agents SDK with BedrockModel(model_id=os.environ["BEDROCK_MODEL_ID"], guardrail_id=..., guardrail_version=...). Each @tool must call raasta.authz.authorize as Principal("Agent","saathi") and write_audit before doing anything. The agent only answers from Memory Book facts; if none match it must say "Pakka nahi pata, Priya se poochte hain" and log the question. Add a fake model for tests. If Bedrock errors, return {"error":"llm_unavailable"}; never invent an answer.`
- C3: `G1 and G2 are done. Implement C3 with Twilio. Polly Kajal neural, hi-IN. Store each synthesized line in S3 (cache by hash) and use <Play> with a presigned URL. Validate X-Twilio-Signature using PUBLIC_BASE_URL. Emit the EMF metrics AskPapaToRingSeconds and EscalationToResponderRingSeconds (namespace Raasta, dimension Service=raasta, CONTRACT.md section 7) from the Twilio status callback.`
- C5: `Implement C5. Open-Meteo has no key: hourly temperature_2m and visibility, daily sunset, timezone Asia/Kolkata. The sundowning report groups Q# rows into minutes-from-sunset buckets exactly like contracts/mocks/sundowning_report.json. Numbers come from code; Bedrock only writes the 3-line summary.`

---

## 6. Sinchana: web, Saathi PWA, phone, video (~27%)

**Kickoff prompt:**
```text
I'm Sinchana. I own the web app (Next.js on Amplify), Papa's Saathi PWA, the OwnTracks phone setup,
the architecture diagram and the demo video for Raasta. Read CLAUDE.md, TEAM_PLAN.md section 6,
docs/BLUEPRINT_v2.md and contracts/CONTRACT.md. Build against the mock API first
(USE_MOCKS=true uvicorn raasta.api:app --port 8002) and contracts/mocks/*.json, and switch each screen
to the live API only when its gate is ✅ in docs/STATUS.md. Work through S1→S6, one PR per task on
branch sinchana/<task>. If a task needs a gate that isn't ✅, tell me the exact wait message from
CLAUDE.md and do the "meanwhile" task. Start with S1.
```

| ID | Task | Needs | Meanwhile (if blocked) |
|---|---|---|---|
| S1 | `web/`: `npx create-next-app@latest web --ts --app --eslint --tailwind`; calm design (warm, large type, Hindi + English labels); typed API client from CONTRACT.md with `NEXT_PUBLIC_USE_MOCKS`; Cognito login (aws-amplify Auth) with a mock login until G2. | G0 (real login: **G2**) | mock login |
| S2 | Routes: `/home` (calm status card, weather, last walk, Memory Book editor, daughter's greeting recorder → `/voice/greeting`), `/rescue` (MapLibre + Amazon Location Maps API key, live position + route home, escalation timeline, **112 banner always visible**, buttons: On my way / Can't / I'm with Papa / Admin close with reason), `/doctor` (sundowning chart from `/reports/sundowning`), `/audit` (Cedar decisions). | G0 (live data: **G4**, **G7**) | build on mocks |
| S3 | `/` landing + **"Walk Papa" simulator** (no login): two scenarios in `web/public/walks/*.json` (normal evening walk; lost at dusk, off route), replay 1 point/sec to `/sim/ping`, show budget meter, current action, escalation stage and the map. Same AWS pipeline as the real phone. | G0 (on AWS: **G3**, **G4**) | replay against mock `/sim/ping` |
| S4 | `/saathi` installable PWA for Papa: two huge buttons ("Saathi se poochiye" records audio → `/saathi/ask` and plays the answer; "Mujhe call karo" → `/saathi/callback`), service worker for Web Push (wrist nudges), `/push/subscribe`, consent screen ("Papa agreed" + date). | G0 (live: **G5**, **G7**) | mock responses |
| S5 | `phone/OWNTRACKS.md`: set up OwnTracks on Papa's Android phone (HTTP mode, URL `<ApiUrl>/gps/ping`, Basic auth, "move" mode, battery optimisation off, interval 15 s). Test 10 min screen-locked in a pocket. Measure the campus loop and send coordinates to Rohan for R4. | G0 (live: **G2**) | write guide + measure campus loop |
| S6 | `docs/architecture.png` (+ source), then own the video from Sat: script below, shot list, edit < 3 min, captions. Tick **G8** when all routes run on the live API. | Sat | screenshots, storyboard |

**Video outline (2:55):** 0:00–0:20 Papa, dusk, fog, the problem + evidence · 0:20–1:35 real campus walk: wrist nudge, off route, watch rings in Hindi, "haan theek hoon" → ladder keeps going (Step Functions on screen), Priya's map unlocks (Cedar), "I'm with Papa", home ENTER closes · 1:35–2:10 Saathi answer + doctor report · 2:10–2:40 architecture + "only GPS closes" test passing + measured latency · 2:40–2:55 live URL, "Walk Papa" button, limitations, 112.

**Prompts:**
- S2: `Implement S2. Use the shapes in contracts/mocks exactly. /rescue: show the 112 banner on every state, call GET /elder/location and render the 403 body ("Papa is home. Live location is private.") as a calm message, not an error. Map: MapLibre GL with the Amazon Location Maps style URL using NEXT_PUBLIC_MAPS_API_KEY.`
- S3: `Implement S3. Generate two walk files around the campus loop Rohan seeded: normal (stays inside corridor, home in 35 min) and lost-at-dusk (leaves corridor after 8 min, keeps walking away). Replay 1 point/sec (sim time 30x) to POST /sim/ping and display risk_budget, action and the incident stage from GET /elder/status?elder=papa-demo.`

---

## 7. Subhash: AWS accounts, deploy, ops, submission (~15%, least code)

**Kickoff prompt:**
```text
I'm Subhash. I own AWS accounts, deploys, monitoring, the gate board and the submission for Raasta.
I write very little code. Read CLAUDE.md, TEAM_PLAN.md section 7 and docs/STATUS.md. Walk me through
U1→U7 one at a time: give me the exact commands, check the output with me, and tick the gate in
docs/STATUS.md when it passes. Tell me which teammates to notify after each gate.
```

| ID | Task | Gate |
|---|---|---|
| U1 | Push this scaffold to `main` (`git push -u origin main`), add teammates as collaborators, protect `main` (require PR + CI). Post "G0 done, pull main" in chat. | **G0** |
| U2 | Account checks in **ap-south-1**: run `./scripts/check_aws.sh` (✅ script written). | **G1** |
| U3 | Twilio: upgrade (~$20, removes "press any key"), buy a number, verify each team phone; verify an SES sender email. After the first deploy run `./scripts/make_secret.sh` (✅ written: generates device key + VAPID keys, asks for Twilio/SES, fills `raasta/runtime`). | **G1** |
| U4 | `cdk bootstrap`, then `./scripts/deploy.sh -c budgetEmail=<you>` (✅ written: tests → build → deploy → prints the STATUS.md block → health check); `./scripts/create_users.sh <UserPoolId>` (✅ written); later run Rohan's seed (**G3**) and `./scripts/deploy.sh --live` when asked. | **G2**, G3 |
| U5 | Amplify Hosting: connect the repo, app root `web/`, env vars from STATUS.md; add the Amplify URL as `-c webOrigin=` and redeploy. | **G9** |
| U6 | CloudWatch: dashboard `raasta` (already created) + an X-Ray service map screenshot; `python3 scripts/measure_latency.py --api <ApiUrl> --lat <home lat> --lon <home lon>` (✅ written) → `docs/measured-latency.md`. | **G10** |
| U7 | README "Judge this in 90 seconds" + limitations + AWS table, repo public, submission form, confirm all 4 students verified. | **G11** |

> **Update Thu Dec 17:** Rohan now does all AWS work (U2–U6, gates G1, G2, G3, G9 Amplify, G10 measuring) using two setup guides shared in team chat (Part 1: Steps 1–19, Part 2: Steps 20–29). Subhash keeps: collecting the seed data (walking loops from Sinchana and the family, responder phone numbers; sent to Rohan privately, never in git), the gate board, testing as "the daughter", and the README (draft already on main, `TODO(Gx)` markers). Rohan does the submission (repo public, form, G11).

**U2 commands** (install AWS CLI v2 and `npm i -g aws-cdk` first; `aws configure` with region `ap-south-1`):
```bash
aws sts get-caller-identity
aws bedrock list-inference-profiles --region ap-south-1 --query "inferenceProfileSummaries[?contains(inferenceProfileId,'nova-2-lite')].inferenceProfileId"
aws bedrock-runtime converse --region ap-south-1 --model-id global.amazon.nova-2-lite-v1:0 \
  --messages '[{"role":"user","content":[{"text":"Namaste, ek line mein jawab do"}]}]'
aws polly describe-voices --region ap-south-1 --engine neural --query "Voices[?Id=='Kajal'].[Id,LanguageCode]"
aws verifiedpermissions list-policy-stores --region ap-south-1
aws bedrock list-guardrails --region ap-south-1
aws location list-trackers --region ap-south-1
```
If the Bedrock call fails: enable model access in the console. If Nova 2 Lite is not reachable from ap-south-1, deploy with `-c bedrockModelId=<profile that works>` and note it in STATUS.md. If Polly Kajal neural is missing in ap-south-1, tell Chaithanya so Polly is called from another region.

**Secret** (`raasta/runtime`, JSON):
```json
{ "twilio_account_sid": "", "twilio_auth_token": "", "twilio_from_number": "+1...",
  "device_key": "<random 32 chars>", "sim_key": "<random>", "vapid_public": "", "vapid_private": "",
  "vapid_subject": "mailto:<team email>", "ses_from": "<verified email>" }
```
`aws secretsmanager put-secret-value --secret-id raasta/runtime --secret-string file://secret.json --region ap-south-1` (then delete `secret.json`).

**Deploy** (from repo root; `scripts/deploy.sh` does all of this):
```bash
./scripts/build_lambda.sh
cd infra && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cdk bootstrap aws://<account>/ap-south-1
cdk deploy -c useMocks=true -c budgetEmail=<you>     # G2 (web can use it at once)
cdk deploy -c useMocks=false                          # after G4; every redeploy: build_lambda.sh first
```

**Auto-deploy** (`.github/workflows/deploy.yml`): after the one-time setup below, every merge to `main` runs the tests, builds and deploys; the run summary shows the values for STATUS.md. Nobody needs to run `deploy.sh` again. The workflow does nothing until `AWS_DEPLOY_ROLE_ARN` is set.

One-time setup (after the first manual deploy, so `cdk bootstrap` is done):
1. AWS IAM → Identity providers → Add provider → OpenID Connect, URL `https://token.actions.githubusercontent.com`, audience `sts.amazonaws.com`.
2. IAM → Roles → Create role → Web identity → that provider, audience `sts.amazonaws.com`, org `RohanNK86`, repo `WinterHack`, branch `main`. No managed policy; add an inline policy allowing `sts:AssumeRole` on `arn:aws:iam::*:role/cdk-*`. Name it `raasta-github-deploy`.
3. GitHub repo → Settings → Secrets and variables → Actions → Variables: `AWS_DEPLOY_ROLE_ARN` = the role ARN, `USE_MOCKS=true`. (Rohan, as repo owner, does this or gives Subhash admin.)

Switching modes = edit a variable, then Actions → deploy → Run workflow: `USE_MOCKS=false` (after G3), `VOICE_FAKE=false` and `PUSH_FAKE=false` (after G5), `WEB_ORIGIN=<Amplify URL>` (G9). **Freeze before recording the demo:** `DEPLOY_ENABLED=false`.
Still manual (one time, never in CI): `make_secret.sh`, `create_users.sh`, `seed_demo.py`.

---

## 8. Rules of the road

- **Gate board is the truth.** Ticking a gate = it works on AWS, not "almost".
- **Feature freeze Saturday 3 PM.** After that only bug fixes, docs and video.
- **One feature that works beats five that almost do.** If something is late, cut scope, not the safety tests.
- **Never commit secrets.** Phone numbers, Twilio tokens and passwords go in Secrets Manager or team chat.
- **The video is all judges see.** Sinchana owns it; everyone sends clips and screenshots to Sinchana as they go.
- Stuck for more than 30 minutes? Post in team chat with the error and what you tried.
