# Demo video: script (target 2:55, hard limit < 3:00)

Owner: Sinchana. Shoot Saturday 5:30 PM at dusk (G10), edit Sunday, upload unlisted, link in README by 10 PM (G11).
Voice-over (VO) in English; Papa's and Saathi's lines stay in Hindi with **burned-in English captions** ([`captions.srt`](captions.srt)).
Shots are numbered as in [`SHOT_LIST.md`](SHOT_LIST.md).

| Time | Picture | Sound / VO | On-screen text |
|---|---|---|---|
| **0:00–0:20** · Problem | S1 Papa (walker) leaves the gate at dusk, fog, shawl. S2 street light flickers on. | VO: "Every winter evening, Papa walks the same loop. He has early dementia. In December the sun sets at 5:20, and in the fog one wrong turn looks like every other lane." | "Early dementia · dusk 5:20 PM · 7 °C, fog" |
| | S3 close-up: phone into pocket, watch on wrist. | VO: "Raasta needs only the phone in his pocket and a ₹1,500 calling watch. No new habit." | "Phone = brain · ₹1,500 watch = what he notices" |
| **0:20–0:45** · Normal walk | S4 laptop: web `/` → **Walk Papa → Normal evening walk**. Budget stays 100. | VO: "On his usual route, on time, nothing happens. In any weather. And nobody can see where he is." | "Normal walk: no alert. Location private." |
| **0:45–1:35** · Lost at dusk (real campus walk) | S5 walker leaves the route. S6 screen: budget draining, "off route". | VO: "When he leaves his route as the light goes, a Winter Risk Budget starts to drain. Dusk, cold and fog make it drain faster. Plain code, no AI deciding." | "Off route × dusk × fog → budget drains" |
| | S7 watch close-up: nudge buzzes "Papa, andhera ho gaya hai. Ghar chaliye." | (watch buzz) | caption |
| | S8 watch rings, walker answers on the wrist: "Haan, theek hoon." | Papa: "Haan, theek hoon." | "“Yes, I'm fine.” Logged, not trusted." |
| | S9 Step Functions console: graph moves ASK_PAPA → DAUGHTER. | VO: "Saying 'I'm fine' never closes an alert. The ladder keeps going: Priya, then the neighbour, then the colony guard." | "Step Functions: waits for proof" |
| | S10 Priya's phone: `/rescue` before (green "Papa is home. Live location is private.") then after: map unlocks. | VO: "Priya sees his live location only now, because the ladder reached her. That rule is written in Cedar, not in a prompt." | "Cedar: map only once the ladder reaches you" |
| | S11 responder reaches him, taps **I'm with Papa** (≤ 50 m). Calls stop. | VO: "A neighbour within 50 metres says 'I'm with Papa', and the calls stop." | "≤ 50 m check" |
| | S12 they walk back in through the gate. `/rescue` timeline: "Closed: home". | VO: "Only when his phone's GPS confirms he is home, twice, a minute apart, does the alert close." | "Only GPS closes" |
| **1:35–2:10** · Saathi + doctor | S13 Papa's phone `/saathi`: taps **Saathi se poochiye**: "Priya kab aayegi?" Answer plays in Kajal's Hindi voice. | Saathi: "Papa, Priya Shanivaar ko subah das baje aayegi." | caption |
| | S14 `/home` Memory Book: the fact that answer came from. | VO: "Saathi answers only from facts the family wrote. If it doesn't know, it says so: 'Pakka nahi pata, Priya se poochte hain.'" | "Grounded answers · Bedrock Guardrail" |
| | S15 `/doctor` sundowning chart: peak 0–40 min after sunset. | VO: "He asked 'when is Priya coming' eleven times this week, mostly just after sunset. That's a pattern to show his doctor, not a diagnosis." | "A pattern for his doctor, not a diagnosis" |
| **2:10–2:40** · How it's built | S16 `docs/architecture.png`, slow zoom along the alert path (red). | VO: "OwnTracks GPS into Amazon Location, a deterministic risk engine on Lambda, EventBridge and Step Functions for the ladder, Cedar in Verified Permissions for every privacy decision, Bedrock for Saathi's words." | "AWS ap-south-1" |
| | S17 terminal: `pytest -q` → the "only GPS closes" safety tests pass. | VO: "Safety rules are tests." | "test_safety.py ✓" |
| | S18 `docs/measured-latency.md` table. | VO: "Measured on AWS: ping to budget in X milliseconds, decision to watch ringing in Y seconds." | real numbers from G10 |
| **2:40–2:55** · Try it | S19 live URL in a fresh browser, **Walk Papa** button; `/audit` table flash. 112 banner. | VO: "Try it yourself, no login: Walk Papa. Raasta is not an emergency service; 112 is always on screen. If he leaves his phone at home, Raasta thinks he's home. We say so." | live URL · "112 always shown" |

**Word budget:** ~290 spoken words ≈ 2:20 of VO; the rest is Hindi lines and screen time. Read the VO once against a timer before recording.

## Rules while filming
- Real phone numbers, the device key and Cognito passwords must never be on screen. Blur the browser address bar if it shows tokens.
- Before recording: Subhash sets `DEPLOY_ENABLED=false` (deploy freeze, TEAM_PLAN §7).
- Use `papa-demo` (campus) for the real walk. The Lucknow elder `papa` is for screenshots only.
- Everyone sends clips and screenshots to Sinchana as they go (TEAM_PLAN §8). Name files `S<shot>_<name>_<take>.mp4`.
