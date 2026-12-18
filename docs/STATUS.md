# Gate board

The owner ticks a gate (✅ + time + note) and pushes. Agents check this file before any task marked "needs Gx".

| Gate | What "done" means | Owner | Target (IST) | Status |
|---|---|---|---|---|
| **G0** Scaffold on `main` | Repo pushed: contract, mocks, policies, risk engine, CDK, tests green | Subhash | Thu 6 PM | ✅ Thu Dec 17, commit 7d40e2c on main |
| **G1** Accounts ready | All checks in TEAM_PLAN.md §Subhash U2 pass (Bedrock Nova 2 Lite from ap-south-1, Polly Kajal, AVP, Guardrails, Location in ap-south-1; Twilio upgraded and a call to an Indian mobile rings the Fire-Boltt with no key press; SES sender verified; all 4 students verified) | Rohan (AWS) · Subhash (students verified) | Thu 9 PM | ⬜ |
| **G2** First deploy | `cdk deploy` done with `useMocks=true`; outputs pasted below; Cognito test users created; `raasta/runtime` secret filled | Rohan | Thu midnight | ✅ Dec 17, Rohan's terminal output confirms deployment, health check, runtime secret and all four demo users |
| **G3** Demo data seeded | `scripts/seed_demo.py` (Rohan) run by Rohan (loops + phone numbers from Subhash): geofences `home` + `corridor` for `papa` (Lucknow) and `papa-demo` (campus), profiles, responders, memory facts | Rohan | Fri 10 AM | ✅ Dec 18, seeded with the measured campus loop (same loop for `papa` and `papa-demo`); responders priya, sharma-ji, guard-1 and Papa's phone set. Phone numbers and coordinates stay private, outside git. |
| **G4** GPS pipeline real | `/gps/ping`, `/sim/ping`, geofence handler, risk actions, `/elder/status`, `/elder/location` real and deployed; OwnTracks pings land | Rohan | Fri 2 PM | ⬜ |
| **G5** Voice + push real | `raasta.voice` and `raasta.push` real; ask-papa call rings the Fire-Boltt and speaks Hindi; wrist nudge shows on the watch | Chaithanya | Fri 5 PM | ⬜ |
| **G6** Escalation end to end | Sim walk → ASK_PAPA → ladder → "I'm with Papa" → home ENTER closes; Cedar audit rows written | Rohan | Fri 11 PM | ⬜ |
| **G7** Saathi real | `/saathi/ask` (text + audio), callback flow, memory CRUD, sundowning report real | Chaithanya | Fri 11 PM | ⬜ |
| **G8** Web on live API | All web routes use the deployed API + Cognito; mocks only behind a flag | Sinchana | Sat 12 PM | ⬜ |
| **G9** Live URL + feature freeze | Amplify URL live; zero-login "Walk Papa" works end to end from a fresh browser | Rohan (Amplify) + Sinchana | Sat 3 PM | ⬜ Amplify URL is live (see `AmplifyUrl` below); the zero-login Walk Papa check from a fresh browser is still to do. |
| **G10** Dusk shoot + latency | Real campus walk filmed; `docs/measured-latency.md` has real numbers | Everyone (Rohan measures) | Sat 6:30 PM | ⬜ |
| **G11** Submitted | Video < 3 min, README, repo public, form submitted | Rohan (README: Subhash, video: Sinchana) | Sun 10 PM | ⬜ |

## Deployed values (Rohan fills at G2)

```
ApiUrl=https://54z9it4lal.execute-api.ap-south-1.amazonaws.com
UserPoolId=ap-south-1_Q0zZ9sP2G
UserPoolClientId=7l4ami7p7efl8kq9m91j0jkg29
MapsApiKey=      (value: aws location describe-key --key-name raasta-web-maps; baked into the web build)
AudioBucket=raasta-audiobucket96beecba-og77bf9ddpib
StateMachineArn=arn:aws:states:ap-south-1:211017377175:stateMachine:raasta-escalation
AuthzEngine=local
PolicyStoreId=         (not provisioned; local Cedar)
GuardrailId=pqdzhuz6llyq
TableName=RaastaTable
TrackerName=raasta-tracker
MapsApiKeyName=raasta-web-maps
EventBus=raasta
AmplifyUrl=https://raasta-web.amplify.app   (zip upload; rebuild `web/` and re-upload to update)
Test users: priya (familyadmin, family), rohit (family), sharma-ji (neighbour), guard-1 (guard). Passwords: team chat only.
```

## Notes / blockers
- First mock deployment succeeded on Dec 17 at 23:23 IST: `Raasta` reached `CREATE_COMPLETE`, and the helper's deployed `/health` check returned `ok=true`, `authz_engine=local`, `region=ap-south-1`, `mocks=true` (user-provided terminal output). Subsequent terminal output confirms the runtime secret was saved and all four Cognito demo users were created with sub values. Twilio fields remain blank while voice is fake. G2 is complete; measured demo data is the next prerequisite.
- Rohan requires account `211017377175` to remain on the Free account plan. Deploy with `scripts/aws_windows.ps1 -FreePlan`: the same Cedar policy files execute inside Lambda (`AUTHZ_ENGINE=local`), with audit logging. Managed Verified Permissions is omitted because this account rejects it with a subscription/access error. For this deployment, validate local Cedar instead of the managed AVP portion of G1; all other gate evidence is still required.
- Earlier `Raasta` creation attempts rolled back first on account restrictions/duplicate CORS origins, then on API Gateway configuring `/sim/ping` throttling before the route existed. Fixes include unique CORS origins, Free-plan local Cedar, and an explicit stage-to-route dependency. Six infrastructure regression tests, Free-plan synthesis and the subsequent mock cloud deployment pass. The successful `CDKToolkit` bootstrap is reusable.
- Bedrock model access was pending AWS account verification. No live gate is complete solely from local tests or a successful mock deployment.

- Dec 18: redeployed with `-UseMocks false -VoiceFake false -PushFake false -WebOrigin https://raasta-web.amplify.app`. `/health` returns `mocks=false`; the CORS preflight from the Amplify origin returns 200 (explicit unauthenticated `OPTIONS` route; maps key `ForceUpdate` set). Twilio and SES details are in `raasta/runtime`. Twilio is still a trial account, so calls play a trial message and need a key press; upgrade before the shoot (G1 needs a call with no key press).
- Bedrock Nova 2 Lite returns `Operation not allowed` from the console and the CLI in ap-south-1: an account restriction, not a permission or code problem. G1 and G7 stay open until it is fixed; the API returns `llm_unavailable` meanwhile.
- For the shoot, Papa's phone and watch are Rohan's. Before filming, change Papa's `phone_e164` in the private seed file and run the seed again, and add that number to Twilio Verified Caller IDs.
