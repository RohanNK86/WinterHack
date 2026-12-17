# Raasta: blueprint v2 (fixed)

*A winter walk-home companion for a parent with early dementia. A pocket phone is the brain, a ₹1,500 Fire-Boltt Bluetooth-calling watch is what he notices, and AWS enforces the safety rules in code.*

Winter Hacks 2026 (WeMakeDevs × AWS Builder Center) · Dec 17–20 · submit by Sunday 10 PM IST (form closes midnight) · Region `ap-south-1`.

---

## 1. The person and the moment

Papa, 74, Lucknow, early dementia. His usual walk starts at 5:00 PM. In December the sun sets at 5:20, fog rolls in, it is 7°C, and the lane he has walked for 30 years suddenly looks like nowhere.

| Evidence | Source |
|---|---|
| ~8.8 million Indians over 60 (7.4%) live with dementia | [LASI-DAD, *Alzheimer's & Dementia* 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10338640/) |
| Up to half of people with dementia not found within 24 h suffer serious injury or death; most go missing during ordinary routines | [Rowe et al., *BMC Geriatrics* 2011](https://pmc.ncbi.nlm.nih.gov/articles/PMC3141319) |
| Going missing at night and being gone > 24 h both predict harm | [UCL 2026](https://www.ucl.ac.uk/news/2026/may/harm-missing-incidents-among-people-dementia) |
| Hypothermia is one recorded pattern of death after going missing | [Japanese J. of Geriatrics](https://www.jstage.jst.go.jp/article/geriatrics/53/4/53_363/_article/-char/en) |
| Less winter light → more body-clock disruption and evening agitation | [PMC9324910](https://pmc.ncbi.nlm.nih.gov/articles/PMC9324910) |

## 2. One evening

1. **Pre-walk nudge.** 4:45 PM, the watch buzzes (a Web Push from Papa's Saathi PWA, mirrored to the watch): *"Papa, 5:20 pe andhera ho jayega. Shawl pehen lijiye, 7° hai."* Phone battery under 30%? *"Phone charge kar lijiye."*
2. **Quiet by default.** On his usual route and on time, Raasta does nothing, in any weather. Nobody sees his location.
3. **Winter Risk Budget.** Only something unusual (off route, overdue, phone silent) drains the budget. Dusk, cold and fog make it drain faster (capped).
4. **Ask Papa first.** At B ≤ 20 his phone rings and he answers **on his wrist**: Priya's own recorded voice, then Polly Hindi guidance with the real place name and the walking route home: *"Papa, aap Aminabad market mein hain. Chai ki dukaan ke paas ruk jaiye."* His "haan, theek hoon" is logged, **not** treated as proof.
5. **Escalation ladder.** Priya → (if she accepts, she gets time to reach him) → neighbour → colony guard → everyone, 112 always visible. Each person sees the live map **only once the ladder has reached them**.
6. **"I'm with Papa".** A responder whose phone is within 50 m of him taps it: paging stops, the incident stays open.
7. **Found = GPS.** The incident closes only when Location Service reports a home ENTER **and** the next ping 60 s later is still inside. Exception: a family admin can close with a written reason, only after someone is with him (hospital, relative's house). Audited.
8. **Saathi.** Papa taps Saathi on his phone (or it calls him back on the wrist) and asks *"Priya kab aayegi?"* He gets the same calm, true answer from the family's Memory Book every time. No fact? *"Pakka nahi pata, Priya se poochte hain."*
9. **For the doctor.** Repeated questions are timed against sunset. Sunday 9 AM the family gets an email: *"'Priya kab aayegi' 11 times this week, mostly 5:15–6:00 PM, right after sunset."* Suggestions: walk earlier, lights on at 5:10. *A pattern to show his doctor, not a diagnosis.*

## 3. What changed from v1, and why

| # | v1 problem | v2 fix | Where |
|---|---|---|---|
| 1 | Risk budget escalated a normal walk (Papa's own 5 PM walk used ~110 points by sunset) | Drain only when unusual; weather multiplier capped at 3×. Table in §4, asserted in tests | `backend/raasta/risk.py`, `tests/test_risk_budget.py` |
| 2 | Cedar Rule 2 matched only `Incident::"active"` (never fired); `principal.id` invalid | 10 policies, schema-validated, 26 safety tests; only `System::"geofence-handler"` may close | `policies/`, `tests/test_safety.py` |
| 3 | Cedar trusts the caller's context | Only the geofence handler may set the GPS-proof string; a test greps the code | `tests/test_safety_code.py` |
| 4 | PWA cannot stream GPS with the screen locked | **OwnTracks** (open source, HTTP mode) streams GPS in the background; PWA only for Saathi + push | `phone/` |
| 5 | Twilio trial plays "press any key" | Upgraded Twilio account (Subhash, gate G1) | `docs/STATUS.md` |
| 6 | Watch speed-dial needs an inbound Indian number | **Callback**: Saathi button → Twilio calls him → he talks on the wrist | `/saathi/callback` |
| 7 | "Bluetooth audio from PWA" backup unlikely (watch = call profile only) | Dropped. Fallback = Web Push text on the watch + phone speaker | `raasta/push.py` |
| 8 | SMS to India needs DLT sender registration | Wrist nudges and family alerts via **Web Push**; SNS SMS best-effort; calls via Twilio | `raasta/push.py` |
| 9 | GPS jitter flaps ENTER/EXIT | Tracker `PositionFiltering=AccuracyBased` + 60 s home debounce | `infra/`, `geofence_event.py` |
| 10 | GPS-only closure fails in hospital / phone-dead cases | `WITH_RESPONDER` state + audited admin close with reason | ASL + policies 05/06 |
| 11 | Escalation and "wait for home" need to run together | One token per stage stored on the incident; whoever resumes sends `{outcome}` | `infra/statemachine/escalation.asl.json` |
| 12 | Nova 2 Lite not confirmed in ap-south-1 | Global inference profile `global.amazon.nova-2-lite-v1:0` (verify at G1; README notes prompts may be processed outside India) | `cdk.json` |
| 13 | "Zero hallucination", "clinical evidence" | Bedrock **Guardrail contextual grounding** + "not sure" answer; "a pattern to show his doctor" | `stack.py` |
| 14 | No limitations | README: phone left at home = looks home; not a medical device; 112 always shown; Papa's consent step at setup | `README.md` |

## 4. Winter Risk Budget (deterministic, `raasta/risk.py`)

```
route_drain = 0  inside route corridor AND elapsed ≤ usual + 10 min
            = 2  inside corridor but overdue
            = 6  outside corridor, or no GPS ping for 5 min
m = min(3, m_light × m_temp × m_fog)   light 1 / 1.3 (≤15 min to sunset) / 1.8 (after)
                                        temp 1 (>15°C) / 1.2 (10–15) / 1.5 (<10)
                                        fog  1 (>1 km) / 1.2 (400 m–1 km) / 1.5 (<400 m)
ΔB per minute = route_drain × m          B ≤ 40 nudge · B ≤ 20 ask Papa · B = 0 escalate
```

| Situation | Drain/min | Wrist call | Escalation |
|---|---|---|---|
| Usual route, on time, any weather | 0 | never | never |
| Off route, mild daylight | 6 | 13.3 min | 16.7 min |
| Overdue on route, after sunset, 7°C | 5.4 | 14.8 min | 18.5 min |
| Off route, after sunset, cold, fog | 18 | 4.4 min | 5.6 min |

## 5. AWS: every service has one job

| Job | Service | Why this one |
|---|---|---|
| Papa's position, home + route geofences, ENTER/EXIT | **Amazon Location Service** trackers + geofence collection | Geofence evaluation with zero polling code; accuracy filtering |
| "Aap Aminabad market mein hain" | **Location Places** (reverse geocode) | Real place names in the Hindi call |
| Walking route home on the call and the map | **Location Routes** | Directions Papa can follow; route line for responders |
| Rescue map tiles in the web | **Location Maps** (API key) | No third-party map provider |
| Geofence events → handlers; risk actions → workflow | **Amazon EventBridge** (default + `raasta` bus) | Decoupled; ENTER/EXIT arrive as events |
| Weather every 5 min; weekly doctor report | **EventBridge Scheduler** | Cron with IST time zone |
| Escalation ladder that waits for proof | **AWS Step Functions** (`waitForTaskToken`) | Timeouts, retries, visual run history for the video |
| Every authorization decision | **Cedar** policies in **Amazon Verified Permissions** (cedarpy locally) | Same policy files in CI and production; policy ids in the audit |
| Saathi answers | **Strands Agents** + **Amazon Bedrock** (Nova 2 Lite) | Model chooses words; tools are Cedar-checked |
| "Never guess" | **Bedrock Guardrails** (contextual grounding + no medical advice) | Grounding enforced by AWS, not by prompt |
| Hindi voice | **Amazon Polly** (Kajal, neural) | Natural Hindi/Hinglish |
| Papa's spoken question | **Amazon Transcribe** (hi-IN, streaming) | Hindi STT |
| All state | **Amazon DynamoDB** single table (PITR, TTL, GSI) | Cheap, serverless, TTL cleans pings |
| Audio (greetings, answers) | **Amazon S3** (presigned URLs, lifecycle) | Daughter's real voice, never cloned |
| API | **API Gateway HTTP API** (JWT authorizer, throttling) + **AWS Lambda** (Python 3.12, arm64, X-Ray) | Serverless, pay per call |
| Family / neighbour / guard / admin identity | **Amazon Cognito** (groups) | Roles map to Cedar principals |
| Web hosting | **AWS Amplify Hosting** (Next.js) | Git push → live URL |
| Secrets (Twilio, device keys, VAPID) | **AWS Secrets Manager** | Nothing in env files |
| Weekly report email | **Amazon SES** | Family inbox |
| Fallback SMS / ops topic | **Amazon SNS** | Best-effort (DLT) |
| Metrics, alarms, traces, latency numbers | **CloudWatch** (dashboard, alarms, logs) + **X-Ray** | Measured latency in the README |
| Cost guard | **AWS Budgets** | $50 alert |
| Infra as code | **AWS CDK** → CloudFormation | One `cdk deploy` |
| Non-AWS, on purpose | Twilio (outbound calls to Indian mobiles), OwnTracks (background GPS), Open-Meteo (weather) | Each removes a day-1 blocker; README explains |

## 6. Honest limitations (goes in README)

Not a medical device or an emergency service; 112 is always shown. If Papa leaves his phone at home, Raasta thinks he is home. Bluetooth-calling Fire-Boltt models only; others get text-only nudges. Bedrock prompts may be processed outside India via the global inference profile. Location history older than 7 days is deleted (TTL). Papa agreed to this on setup (recorded consent step).
