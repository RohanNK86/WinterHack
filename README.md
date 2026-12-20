<div align="center">

# 🧣 Raasta

### *A little closer to home.*

**A winter walk-home companion for a parent living with early dementia.**

![Winter Hacks 2026](https://img.shields.io/badge/Winter%20Hacks-2026-c2562e?style=for-the-badge)
![Built on AWS](https://img.shields.io/badge/Built%20on-AWS%20Mumbai-ff9900?style=for-the-badge&logo=amazonaws&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776ab?style=for-the-badge&logo=python&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-App%20Router-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![Tests](https://img.shields.io/badge/tests-265%20passing-2e7d32?style=for-the-badge)

**[🌐 Live demo](https://raasta-web.amplify.app/#try-raasta)** · **[⌚ Watch preview](https://raasta-web.amplify.app/#on-his-wrist)** · **[🏗️ Architecture](#architecture)** · **[☁️ AWS services](#aws-services)** · **[🧪 Run locally](#run-locally)**

*Winter Hacks 2026 · WeMakeDevs × AWS Builder Center*

</div>

---

> 💡 **The model chooses words. Code decides actions.** Risk, paging, location access and closing an incident are plain code and Cedar policies, never a model's output.

## ✨ At a glance

| | |
| --- | --- |
| 👴 **Who it is for** | Families of a parent with early dementia who walks alone in the evening. |
| 🌫️ **The problem** | Dusk, cold and fog turn one wrong turn into a long time out in the cold. |
| 🛡️ **What it does** | Watches for a wrong turn as winter closes in, then calls Papa and the people he knows, in order. |
| 📱 **What it needs** | The phone in his pocket and a Bluetooth-calling watch. No new habit. |
| 🔒 **Privacy first** | Nobody sees his location on an ordinary walk. The map opens only when an alert reaches you. |
| 🗣️ **Hindi companion** | Saathi answers Papa's questions by voice, only from facts his family wrote. |
| ☁️ **Where it runs** | AWS Mumbai (`ap-south-1`), deployed as code with AWS CDK. |

## 🚀 Highlights

- 📉 **Winter Risk Budget:** off-route, overdue or silent walks drain a score, and dusk, cold and fog multiply the drain up to 3×.
- 🪜 **Escalation ladder:** Papa, then daughter, neighbour, guard, and everyone, run by AWS Step Functions with timeouts at each stage.
- ✅ **Only GPS closes an alert:** "Haan, theek hoon" is logged but never trusted. Home must be confirmed by GPS twice, a minute apart.
- 🧾 **Every decision is audited:** Cedar policies decide who sees location, and each decision is written to DynamoDB.
- 🩺 **A pattern for his doctor:** repeated questions around sunset and evening-walk metrics, reported weekly. Not a diagnosis.

## ❄️ The winter problem

Papa takes the same evening walk every day. In winter, the sun can set while he is still out. Fog hides familiar landmarks, and a wrong turn leaves him out in the cold for longer. His family needs to know when to step in while giving him the privacy to take an ordinary walk on his own.

Raasta uses the phone in Papa's pocket for background GPS and a Bluetooth-calling watch for Hindi nudges and calls. On a routine walk, it stays quiet. If he strays, runs late, or loses phone signal, winter conditions make it reach out sooner. If Papa still needs help, Raasta contacts the people he knows in order and gives notified responders a walking route to help him get home.

## 🎬 Try the live demo

1. Open the demo and choose **Normal evening walk**. Watch Papa stay on his route and the risk budget stay at 100. [Open Walk Papa](https://raasta-web.amplify.app/#try-raasta)
2. Run **Lost at dusk**. Watch the budget fall and the timeline change as Papa leaves the usual corridor. The scripted evening starts at 7 °C with 300 metres of visibility and a 5:20 PM sunset. The winter panel shows Papa's pre-walk reminder and uses live weather when available.
3. Tap the ringing watch preview to see what answering on the wrist looks like. The public simulator uses a shared demo profile and a recorded campus route. The watch preview is interactive in the browser. [Open the watch preview](https://raasta-web.amplify.app/#on-his-wrist)

The signed-in family portal adds the Memory Book, a rescue map and incident timeline, authorization audits, and reports a family can share with a doctor. [Open the family portal](https://raasta-web.amplify.app/login/)

## 🧭 How Raasta decides when to help

Every walk starts with a **Winter Risk Budget** of 100. Going off route, running more than 10 minutes past the usual walk time, or going five minutes without a GPS fix while out drains the budget. Dusk, cold, and fog multiply that drain by up to **3×**. A routine, on-time walk with a working signal keeps its full budget even in the worst weather. [Risk engine](backend/raasta/risk.py)

| What Raasta sees | What it does |
| --- | --- |
| Cold, early darkness, or a low battery before the walk | Sends a reminder about taking a shawl, the time it gets dark, or charging the phone. |
| Budget reaches **40** | Sends Papa a Hindi nudge through the phone's Web Push subscription. A compatible paired watch can display it. |
| Budget reaches **20** | Opens an incident and starts the **Ask Papa** stage in Step Functions. Twilio calls the phone so Papa can answer on his wrist and hear the way home in Hindi. |
| The check-in expires without confirmed safety | Pages the daughter or immediate family, then a neighbour, then the colony guard, then all configured responders. Each stage has a timeout, and an accepted alert gives the responder time to reach Papa. |
| Budget reaches **0** | Publishes an `ESCALATE` risk event. The escalation workflow started at 20 and advances through its stage timeouts and responder actions. |
| Papa re-enters the home geofence and a later GPS fix confirms it after **at least 60 seconds** | Closes the incident, resumes the workflow with the confirmed-home outcome, and sends an update to responders who were already alerted. |

- **Location access follows the incident.** Cedar hides live location while Papa is home and allows it only to eligible responders already notified about an active incident. The audit records the policy decision. [Cedar policies](policies/)
- **Being with Papa and getting home are different states.** A notified responder must be within 50 metres of the last GPS fix to mark **I'm with Papa**. A family admin can then close the incident with an audited reason, for example if Papa went to a relative's home. Automatic closure requires confirmed home GPS. A verbal reply is recorded on the incident timeline. [Rescue logic](backend/raasta/rescue.py) · [Home confirmation](backend/raasta/handlers/geofence_event.py)
- **Saathi answers within defined limits.** The Hindi companion uses facts from the family's Memory Book, the current time, and directions generated by application code. Cedar limits its tools, Bedrock Guardrails checks answers, and Saathi defers to family when the source cannot support an answer. The agent cannot retrieve raw live location, page responders, or close incidents. [Saathi agent](backend/raasta/agent/saathi.py)
- **Families can see patterns over time.** The doctor view shows repeated questions relative to sunset and evening walk metrics including loop time, stops after dark, distance from home, and GPS trace patterns. A scheduled email gives the family the same weekly evidence to discuss with a doctor. [Doctor view](web/app/doctor/page.tsx) · [Weekly report](backend/raasta/handlers/weekly_report.py)

<a id="architecture"></a>

## 🏗️ Architecture

The full system on one page. The sections below break it into the walking and escalation flow, Saathi's Hindi voice, and the scheduled jobs. [Editable source](docs/architecture.svg)

![Raasta on AWS: from phone GPS to a verified return home](docs/architecture.png)

### Walking, escalation, and rescue

```mermaid
flowchart TB
    Phone["Papa's phone · OwnTracks"] -->|POST /gps/ping| Gateway["Amazon API Gateway · HTTP API"]
    Visitor["Family, responders,<br/>and demo visitors"] --> Hosting["AWS Amplify Hosting<br/>Next.js web app"]
    Hosting -->|Sign-in| Cognito["Amazon Cognito"]
    Cognito -->|JWT validation on protected routes| Gateway
    Hosting -->|Demo replay, rescue, and reports| Gateway
    Gateway --> API["AWS Lambda<br/>FastAPI, Cedar, and risk engine"]

    API -->|GPS update and geofence checks| Location["Amazon Location Service<br/>Tracker and geofences"]
    Location -->|ENTER and EXIT| DefaultBus["Amazon EventBridge · default bus"]
    DefaultBus --> Geofence["AWS Lambda · geofence events"]
    API -->|Recheck home after 60 seconds| Home["Home confirmation<br/>Runs in API Lambda"]
    API -->|Profiles, pings, incidents, and audit| Data[("Amazon DynamoDB")]
    Geofence -->|Record ENTER and EXIT| Data
    Home -->|Close incident and record walk| Data

    API -->|ASK_PAPA at 20| RiskBus["Amazon EventBridge<br/>Raasta event bus"]
    RiskBus --> Notify["AWS Lambda · escalation handler"]
    Notify -->|Start execution| Ladder["AWS Step Functions<br/>Escalation ladder"]
    Ladder -->|Wait for stage task token| Notify
    API -->|Authorized responder action| Ladder
    Home -->|Confirmed home| Ladder
    Notify -->|Phone calls| Twilio["Twilio Voice"]
    Twilio -->|Signed call webhooks| Gateway
    Twilio -->|Phone relays call over Bluetooth| Watch["Papa's watch"]
    API -->|Wrist nudge| Push["Web Push"]
    Notify -->|Responder alerts| Push
    Home -->|Home confirmation| Push

    API -->|Authorized place and route lookup| MapServices["Amazon Location<br/>Places and Routes"]
    Hosting -->|Base map tiles| Maps["Amazon Location · Maps"]
```

### Saathi's Hindi voice

```mermaid
flowchart TB
    PWA["Saathi PWA or Twilio call webhook"] --> Gateway["Amazon API Gateway"]
    Gateway --> Voice["AWS Lambda · Saathi and voice"]
    Voice -->|Recorded Hindi| Transcribe["Amazon Transcribe"]
    Transcribe -->|Transcript| Voice
    Voice --> Agent["Strands Agents<br/>Reply generation and Cedar-authorized tools"]
    Agent -->|Memory Book and question log| Data[("Amazon DynamoDB")]
    Agent -->|Screen and ground answers| Guardrail["Amazon Bedrock Guardrails"]
    Agent -->|Answer text| Voice
    Voice -->|Synthesize in Hindi| Polly["Amazon Polly · Kajal"]
    Polly -->|Audio cached by Lambda| S3[("Amazon S3 · private audio")]
    S3 -->|Presigned audio playback| PWA
```

### Weather, signal checks, and weekly reports

```mermaid
flowchart TB
    Schedule["Amazon EventBridge Scheduler"] -->|Every minute| Signal["AWS Lambda · silent-phone check"]
    Signal -->|Risk and incident state| Data[("Amazon DynamoDB")]
    Signal -->|At a risk threshold| Events["Amazon EventBridge<br/>Raasta event bus"]
    Schedule -->|Every 5 minutes| Weather["AWS Lambda · weather refresh"]
    Weather <-->|Sunset, cold, and fog| Meteo["Open-Meteo"]
    Weather -->|Weather context| Data
    Weather -->|Pre-walk reminder| Push["Web Push"]
    Schedule -->|Sunday 09:00 IST| Report["AWS Lambda · weekly report"]
    Data -->|Questions and walk metrics| Report
    Report -->|Optional summary| Bedrock["Amazon Bedrock"]
    Report --> SES["Amazon SES · family email"]
```

The browser calls `/elder/location` for the rescue map. API Gateway validates the Cognito JWT and Lambda checks Cedar before querying Places or Routes. The browser draws the returned position and walking route over Amazon Location map tiles. The PWA submits questions to `/saathi/ask` or schedules a wrist call with `/saathi/callback`. Signed Twilio webhooks return through API Gateway so the same speech pipeline can answer on the call. [API contract](contracts/CONTRACT.md)

<a id="aws-services"></a>

## ☁️ AWS services

| AWS service | What Raasta uses it for |
| --- | --- |
| **AWS Amplify Hosting** | Serves the static Next.js export for the public simulator, Saathi PWA, and family and responder portals. |
| **Amazon API Gateway** | Runs the HTTP API with Cognito JWT authorization on protected routes, browser CORS, and throttling for the API and simulator. |
| **AWS Lambda** | Runs FastAPI and the geofence, escalation, weather, and reporting handlers on Python 3.12 and Arm64. |
| **Amazon Cognito** | Signs in family members, family admins, neighbours, and guards. User-pool groups map to Cedar roles. |
| **Amazon Location Service** | Tracks GPS with accuracy-based filtering, evaluates home and route geofences, resolves nearby place names, calculates walking routes, and serves map tiles. |
| **Amazon EventBridge** | Receives Amazon Location geofence events on the default bus and application risk and incident events on the Raasta bus. |
| **Amazon EventBridge Scheduler** | Checks for a silent phone every minute, refreshes weather every five minutes, and invokes the weekly report on Sundays at 09:00 IST. |
| **AWS Step Functions** | Runs the escalation ladder with callback task tokens, per-stage timeouts, and outcomes for responders and confirmed home arrival. |
| **Amazon DynamoDB** | Holds profiles, GPS pings, incidents, audit records, the Memory Book, push subscriptions, question history, and walk summaries. The table uses on-demand capacity, point-in-time recovery, TTL, and a secondary index. |
| **Amazon S3** | Stores family-recorded greetings and speech audio in a private bucket. Presigned URLs support upload and playback. |
| **Amazon Transcribe** | Converts recorded Hindi (`hi-IN`) from the PWA or the call into text using streaming transcription. |
| **Amazon Polly** | Provides Hindi speech synthesis with the neural Kajal voice. Lambda caches reusable speech audio in S3. |
| **Amazon Bedrock** | **Bedrock Guardrails** screens Saathi for medical advice and checks answer grounding and relevance. Saathi's replies are written by Claude through the Anthropic API, because Bedrock model invocation is not available on this account. The weekly report can also request a short summary from Bedrock. Its Python-computed metrics can be emailed without a generated summary. |
| **Amazon Simple Email Service (SES)** | Sends scheduled family emails with question patterns and evening walk metrics. |
| **AWS Secrets Manager** | Stores device credentials, Twilio credentials, Web Push keys, and backend API credentials for Lambda. |
| **Amazon CloudWatch** | Collects Lambda and workflow logs, exposes Lambda error alarms and a dashboard, and records voice latency metrics from Twilio ringing callbacks. |
| **AWS X-Ray** | Traces Lambda invocations and Step Functions executions. |
| **AWS Identity and Access Management (IAM)** | Provides execution roles and service permissions for the API's backend, schedules, and workflows. The GitHub Actions deployment workflow can assume an IAM role through OIDC. |
| **AWS CloudFormation** | Provisions the backend stack from templates generated by **AWS CDK**. |

The stack also provisions an **Amazon SNS** topic for alerts. The current responder delivery code uses Twilio calls and Web Push. **Amazon Verified Permissions** is supported as a managed Cedar policy store, while the public deployment runs the same policies inside Lambda with `cedarpy`. **AWS Budgets** is an optional cost alert enabled by supplying a budget email at deployment. [CDK stack](infra/raasta_infra/stack.py) · [Public API health](https://54z9it4lal.execute-api.ap-south-1.amazonaws.com/health)

OwnTracks supplies background GPS, Open-Meteo supplies winter weather, Twilio handles calls and signed webhooks, and Web Push delivers alerts to subscribed devices. Strands Agents is the backend framework for Saathi's model and tools, and Claude (Anthropic API) writes its replies.

<a id="run-locally"></a>

## 🧪 Run locally

Use Node.js 20+ for the web app and Python 3.12 for the backend. The web app opens in browser demo mode when no API URL is configured.

```bash
cd web
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000) for the simulator and watch preview. To run the FastAPI mock endpoints and tests, start from the repository root in a separate terminal.

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
USE_MOCKS=true python -m uvicorn raasta.api:app --reload --port 8002
```

On Windows, use `python -m venv .venv` with Python 3.12 and activate it with `.\.venv\Scripts\Activate.ps1`. Set `$env:USE_MOCKS = "true"` before running `python -m uvicorn raasta.api:app --reload --port 8002`. For the web app to use the local API, set `NEXT_PUBLIC_USE_MOCKS=false` and `NEXT_PUBLIC_API_URL=http://localhost:8002` in `web/.env.local`. [Web setup](web/README.md) · [Windows AWS deployment](docs/AWS_POWERSHELL.md) · [Deployment workflow](.github/workflows/deploy.yml)

## ✅ Validation and operating limits

- CI covers risk thresholds, Cedar permissions, GPS-confirmed closure, competing responder actions, and voice and report fallbacks. It also synthesizes the infrastructure stack and builds the web app. [Backend tests](backend/tests/) · [CI workflow](.github/workflows/ci.yml)
- The phone is the GPS source, so a phone left at home cannot track its owner. Wrist calls require a compatible Bluetooth-calling watch paired to a nearby phone. Web Push requires a device subscription.
- DynamoDB raw GPS rows have a seven-day TTL. Per-walk summaries, including rounded stop coordinates, have a 365-day TTL.
- The rescue screen displays **112** for emergencies. Raasta is a caregiver aid. Its reports describe observations for a conversation with a clinician.

## 👥 Team

Rohan · Subhash · Chaithanya · Sinchana
