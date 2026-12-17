# Gate board

The owner ticks a gate (✅ + time + note) and pushes. Agents check this file before any task marked "needs Gx".

| Gate | What "done" means | Owner | Target (IST) | Status |
|---|---|---|---|---|
| **G0** Scaffold on `main` | Repo pushed: contract, mocks, policies, risk engine, CDK, tests green | Subhash | Thu 6 PM | ✅ Thu Dec 17, commit 7d40e2c on main |
| **G1** Accounts ready | All checks in TEAM_PLAN.md §Subhash U2 pass (Bedrock Nova 2 Lite from ap-south-1, Polly Kajal, AVP, Guardrails, Location in ap-south-1; Twilio upgraded and a call to an Indian mobile rings the Fire-Boltt with no key press; SES sender verified; all 4 students verified) | Rohan (AWS) · Subhash (students verified) | Thu 9 PM | ⬜ |
| **G2** First deploy | `cdk deploy` done with `useMocks=true`; outputs pasted below; Cognito test users created; `raasta/runtime` secret filled | Rohan | Thu midnight | ⬜ |
| **G3** Demo data seeded | `scripts/seed_demo.py` (Rohan) run by Rohan (loops + phone numbers from Subhash): geofences `home` + `corridor` for `papa` (Lucknow) and `papa-demo` (campus), profiles, responders, memory facts | Rohan | Fri 10 AM | ⬜ |
| **G4** GPS pipeline real | `/gps/ping`, `/sim/ping`, geofence handler, risk actions, `/elder/status`, `/elder/location` real and deployed; OwnTracks pings land | Rohan | Fri 2 PM | ⬜ |
| **G5** Voice + push real | `raasta.voice` and `raasta.push` real; ask-papa call rings the Fire-Boltt and speaks Hindi; wrist nudge shows on the watch | Chaithanya | Fri 5 PM | ⬜ |
| **G6** Escalation end to end | Sim walk → ASK_PAPA → ladder → "I'm with Papa" → home ENTER closes; Cedar audit rows written | Rohan | Fri 11 PM | ⬜ |
| **G7** Saathi real | `/saathi/ask` (text + audio), callback flow, memory CRUD, sundowning report real | Chaithanya | Fri 11 PM | ⬜ |
| **G8** Web on live API | All web routes use the deployed API + Cognito; mocks only behind a flag | Sinchana | Sat 12 PM | ⬜ |
| **G9** Live URL + feature freeze | Amplify URL live; zero-login "Walk Papa" works end to end from a fresh browser | Rohan (Amplify) + Sinchana | Sat 3 PM | ⬜ |
| **G10** Dusk shoot + latency | Real campus walk filmed; `docs/measured-latency.md` has real numbers | Everyone (Rohan measures) | Sat 6:30 PM | ⬜ |
| **G11** Submitted | Video < 3 min, README, repo public, form submitted | Rohan (README: Subhash, video: Sinchana) | Sun 10 PM | ⬜ |

## Deployed values (Rohan fills at G2)

```
ApiUrl=
UserPoolId=
UserPoolClientId=
MapsApiKey=            (value: aws location describe-key --key-name raasta-web-maps)
AudioBucket=
StateMachineArn=
PolicyStoreId=
GuardrailId=
AmplifyUrl=            (G9)
Test users: priya (familyadmin, family), rohit (family), sharma-ji (neighbour), guard-1 (guard). Passwords: team chat only.
```

## Notes / blockers
- 
