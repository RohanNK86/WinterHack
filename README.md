# Raasta

**A winter walk-home companion for a parent with early dementia.** A pocket phone is the brain, a ₹1,500 Fire-Boltt Bluetooth-calling watch is what he notices, and AWS enforces the safety rules in code.

Winter Hacks 2026 · WeMakeDevs × AWS Builder Center · theme: winter.

| | |
|---|---|
| **Live app** | TODO(G9): Amplify URL |
| **Demo video (< 3 min)** | TODO(G11): video link |
| **Try it without logging in** | Open the live app → **Walk Papa** (simulator, shared demo elder `papa-demo`) |
| **Region** | `ap-south-1` (Mumbai) |

> Not a medical device or an emergency service. **112 is always shown.**

---

## Judge this in 90 seconds

1. **The problem (10 s).** Papa, 74, early dementia, walks at 5 PM. In December the sun sets at 5:20, fog rolls in, it is 7 °C, and a lane he has walked for 30 years suddenly looks like nowhere. Up to half of people with dementia who are not found within 24 h come to serious harm ([Rowe et al. 2011](https://pmc.ncbi.nlm.nih.gov/articles/PMC3141319)).
2. **Open the live app → Walk Papa (20 s).** On the usual route, on time, **nothing happens**, in any weather. Nobody sees his location.
3. **Drag him off route (20 s).** The **Winter Risk Budget** starts draining, faster at dusk, in cold and fog. At 40 his watch buzzes; at 20 his phone rings and he answers **on his wrist** in Hindi, with the real place name and the way home.
4. **The ladder (20 s).** No proof he is safe → daughter → neighbour → colony guard → everyone. Each person sees the live map **only once the ladder reaches them**. "I'm with Papa" works only within 50 m.
5. **Found = GPS (10 s).** "Haan, theek hoon" never closes the alert. Only a Location Service home ENTER that is still true 60 s later does. Every decision is a Cedar policy with an audit row.
6. **For the doctor (10 s).** Repeated questions to Saathi are timed against sunset and emailed weekly: *a pattern to show his doctor, not a diagnosis.*

## Four rules, enforced in code

1. **Winter Risk Budget** ([`backend/raasta/risk.py`](backend/raasta/risk.py)): only something unusual drains it (off route, overdue, phone silent); dusk × cold × fog multiply the drain, capped at 3×. A normal December evening walk never alerts. Asserted in [`test_risk_budget.py`](backend/tests/test_risk_budget.py).
2. **Privacy lives in Cedar** ([`policies/`](policies/)): nobody sees Papa's location while he is home; responders see it only once escalation reaches them. Same policy files in CI (cedarpy) and in production (Amazon Verified Permissions).
3. **"Found" is proven by GPS:** only `System::"geofence-handler"` with a confirmed home ENTER may close an incident, and a test greps the code so nothing else can claim that proof ([`test_safety_code.py`](backend/tests/test_safety_code.py)).
4. **The model chooses words; code decides actions.** Saathi (Strands + Bedrock) answers only from the family's Memory Book, behind a Bedrock Guardrail; it can never read location, page anyone or close an incident.

## Architecture

```mermaid
flowchart LR
  subgraph Papa
    OT[OwnTracks on phone<br/>background GPS]
    W[Fire-Boltt watch<br/>Bluetooth calls + Web Push]
    PWA[Saathi PWA]
  end
  subgraph Family
    WEB[Next.js web<br/>Amplify Hosting]
  end
  OT -->|HTTPS ping| API[API Gateway HTTP API<br/>+ Lambda FastAPI]
  PWA --> API
  WEB -->|Cognito JWT| API
  API --> DDB[(DynamoDB)]
  API --> AVP{{Verified Permissions<br/>Cedar}}
  API --> LOC[Amazon Location<br/>tracker · geofences · places · routes]
  LOC -->|ENTER / EXIT| EB[EventBridge]
  API -->|risk action| EB
  EB --> SFN[Step Functions<br/>escalation ladder]
  SFN --> NOTIFY[Lambda notify]
  NOTIFY -->|call| TW[Twilio] --> W
  NOTIFY -->|Web Push| W
  NOTIFY -->|Web Push| WEB
  PWA --> AG[Strands agent<br/>Bedrock Nova 2 Lite + Guardrail]
  AG --> POLLY[Polly Kajal hi-IN]
  PWA -->|voice| TR[Transcribe hi-IN]
  SCH[EventBridge Scheduler] -->|weather 5 min · weekly report| API
  SCH --> SES[SES weekly email]
```

## AWS: every service has one job

| Job | Service |
|---|---|
| Papa's position, home + route geofences, ENTER/EXIT | **Amazon Location Service** (tracker with accuracy filtering, geofence collection) |
| "Aap Aminabad market mein hain" + the way home | **Location Places** (reverse geocode) + **Location Routes** |
| Rescue map in the web app | **Location Maps** (API key) |
| Geofence events and risk actions | **Amazon EventBridge** (default + `raasta` bus) |
| Weather every 5 min, silent-phone check every minute, weekly doctor report | **EventBridge Scheduler** (IST time zone) |
| Escalation ladder that waits for proof | **AWS Step Functions** (`waitForTaskToken`, one token per stage) |
| Every authorization decision | **Amazon Verified Permissions** (Cedar), policy id in every audit row |
| Saathi answers | **Strands Agents** + **Amazon Bedrock** (Nova 2 Lite) |
| "Never guess", no medical advice | **Bedrock Guardrails** (contextual grounding + denied topics) |
| Hindi voice / Hindi speech | **Amazon Polly** (Kajal, neural) / **Amazon Transcribe** (hi-IN, streaming) |
| All state | **Amazon DynamoDB** single table (PITR, TTL, GSI) |
| Daughter's recorded greeting, spoken answers | **Amazon S3** (presigned URLs) |
| API | **API Gateway HTTP API** (JWT authorizer, throttling) + **AWS Lambda** (Python 3.12, arm64, X-Ray) |
| Family / neighbour / guard / admin identity | **Amazon Cognito** (groups → Cedar roles) |
| Web hosting | **AWS Amplify Hosting** |
| Twilio, device and Web Push keys | **AWS Secrets Manager** |
| Weekly report email / ops topic | **Amazon SES** / **Amazon SNS** |
| Metrics, alarms, traces, measured latency | **Amazon CloudWatch** + **AWS X-Ray** |
| Cost guard | **AWS Budgets** |
| Infra as code, deploy on every merge | **AWS CDK** → CloudFormation, GitHub Actions with OIDC (no stored keys) |
| Non-AWS, on purpose | **Twilio** (calls to Indian mobiles without DLT), **OwnTracks** (background GPS with the screen locked), **Open-Meteo** (weather) |

## Measured, not estimated

TODO(G10): paste the table from [`docs/measured-latency.md`](docs/measured-latency.md) (generated by `scripts/measure_latency.py` from real requests, CloudWatch metrics and Step Functions history).

| Path | p50 | p95 |
|---|---|---|
| GPS ping → risk budget updated | TODO | TODO |
| Ask-Papa decision → watch rings | TODO | TODO |
| Escalation → responder's phone rings | TODO | TODO |
| Home ENTER → incident closed (includes the 60 s debounce) | TODO | TODO |

## Tested

`cd backend && pytest -q`: 160 tests, including the risk table, all Cedar safety rules (schema-validated), the GPS-proof grep, workflow races, two responders competing for one token, flapping ENTER/EXIT and provider failures. CI runs them on every pull request.

## Honest limitations

- Not a medical device or an emergency service; 112 is always shown.
- If Papa leaves his phone at home, Raasta thinks he is home.
- Wrist calls need a Bluetooth-calling watch; other watches get text-only nudges.
- Bedrock prompts may be processed outside India (global inference profile).
- Raw GPS pings expire after 7 days. Evening Walk Metrics keep per-walk summaries, including stop locations rounded to three decimals, for 365 days. Papa agrees to tracking in a recorded consent step at setup.
- The public simulator shares one demo elder, so two judges walking Papa at once see each other's walk.

## Run it locally

```bash
cd backend && python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
pytest -q
USE_MOCKS=true uvicorn raasta.api:app --reload --port 8002
```

Deploy: merges to `main` deploy through [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml); manual deploy with [`scripts/deploy.sh`](scripts/deploy.sh).

## Repo map

| Path | What |
|---|---|
| [`backend/`](backend/) | FastAPI on Lambda: risk engine, GPS ingest, geofence handler, escalation, Saathi agent, voice, push |
| [`policies/`](policies/) | Cedar schema + policies |
| [`infra/`](infra/) | CDK stack + Step Functions definition |
| [`web/`](web/) | Next.js family app, rescue map, Saathi PWA |
| [`contracts/`](contracts/) | API contract + mocks |
| [`docs/`](docs/) | Blueprint, gate board, measured latency |

## Team

Rohan · Subhash · Chaithanya · Sinchana. Built with Claude Code.
