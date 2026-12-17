# Rohan implementation handoff

Implemented R1–R6 on the delivery branch `rohan/backend_architecture`. AWS gates remain unchecked: synthesis and fake-provider tests do not prove a live deployment. Rohan will create and merge the PR after reviewing the branch.

## Completion review and next owners

| Task | Current result | Remaining action / owner |
|---|---|---|
| R1 store | Implemented, moto-tested | Integration review by teammates using the shared helpers |
| R2 GPS / simulator | Implemented, tested locally | Subhash deploys; Rohan + Sinchana verify real OwnTracks pings (G4) |
| R3 geofences | Implemented, tested locally | Rohan verifies real AWS events and home debounce (G4) |
| R4 seed | Script implemented, repeat-run tests pass | Sinchana supplies campus loop; family confirms Lucknow loop; Subhash supplies responder details and runs it (G3) |
| R5 status / location / audit | Implemented, tested locally | Subhash supplies Cognito/API resources; Rohan verifies live Cedar decisions and Location routes (G4) |
| R6 escalation | Implemented against fake providers, tested locally | Chaithanya finishes real voice/push (G5); Rohan verifies the complete ladder (G6) |
| R7 live verification | Blocked by G2/G3, and G5 for real calls | Rohan still owns the AWS end-to-end test after those gates pass |

The coding work is ready for teammate integration. Rohan's assignment is not fully complete until G4 and G6 are demonstrated on AWS. Use `rohan/backend_architecture` as the PR source branch and `main` as the target. No PR number is reserved; GitHub assigns it when Rohan creates the PR.

Copy-ready team handoff (prepared here; not sent to anyone):

> Rohan's backend implementation is on rohan/backend_architecture for integration review. See backend/ROHAN_HANDOFF.md for API details, seed config and tests. Subhash: deploy and fill G2 outputs/secrets/Cognito users, then run the seed script once measured loops and responder details arrive. Sinchana: provide the campus loop, build the frontend against mocks, and use /sim/status for zero-login demo status. Chaithanya: finish voice/push using the existing function signatures and populate weather through C5. Keep fake providers enabled until G5. Rohan will run R7 and verify G4/G6 after the prerequisites pass. Live gates are still pending.

- `raasta/store.py`: Decimal-safe DynamoDB writes, paginated consistent reads, responders, memory/questions, incidents, append-only timelines, notified responders, audit TTLs, raw ping TTLs, state leases and conditional token consumption.
- `raasta/sim.py`: device Basic auth (`papa:<device_key>` from `raasta/runtime`), OwnTracks and simulator ingestion, AWS tracker updates, shared geofence geometry evaluation, risk budget, one incident per walk, risk events and silent-phone checks.
- `raasta/handlers/geofence_event.py`: ordered home/corridor events, home-entry debounce, Cedar GPS closure and workflow callbacks. GPS confirmation also runs on subsequent pings. Home closure between workflow stages is picked up by the next stage.
- `raasta/rescue.py` and Rohan routes in `api.py`: status, Cedar-gated reverse geocode/walking directions, admin audit, ACCEPT/DECLINE, proximity checks and audited admin closure. Identity comes from API Gateway's verified Cognito claims; arbitrary Authorization headers do not establish identity locally.
- `raasta/handlers/escalation_notify.py`: deterministic workflow execution name, stage tokens, Cedar-checked paging, calls/push via Chaithanya's unchanged interfaces. Delivery errors appear as DELIVERY_FAILED timeline entries and leave the stage timeout running.
- `infra/`: silent-phone schedule every minute (real elder only), simulator throttled at 5 requests/sec, geofence event filtering, duplicate workflow-start protection, and one ACCEPT extension for each responder stage.

## Validation

Latest handoff result: **81 tests passed** (one upstream TestClient deprecation warning), including regressions for failed wrist push and workflow lease contention. Ruff and `git diff --check` passed. The Linux ARM64 dependencies, including the native Cedar library, built successfully. An earlier stack synthesis produced 91 resources. The final synthesis recheck is blocked by a Windows EPERM error while CDK renames its copied Lambda asset directory; retries, including an attempted no-staging context, did not resolve it. Subhash must rebuild and synthesize on the deployment machine before deploying the final changes. The latest workflow definition is parsed and its stage/retry transitions are checked by the backend tests.

Handoff review fixes: a failed wrist push is logged and retained as a delivery error while ASK_PAPA/ESCALATE still proceed; escalation stages retry a StateBusy lease collision instead of immediately failing the workflow.

From `backend/`, run `.venv/Scripts/python.exe -m pytest -q` on Windows, or `python -m pytest -q` with the environment activated on other platforms. The original risk and safety tests remain intact. New moto tests cover persistence, GPS paths, auth, flapping ENTER/EXIT, privacy, workflow races, two responders competing for a token, silent phones, provider failures, and repeatable seeding.

The Linux ARM64 dependency bundle can be rebuilt with the existing `scripts/build_lambda.sh`. On Windows with uv, the equivalent dependency command is:

```powershell
uv pip install --target backend/build/lambda --python-platform aarch64-manylinux2014 --python-version 3.12 --only-binary :all: -r backend/requirements.txt
```

Then copy `backend/raasta` to `backend/build/lambda/raasta`, `policies` to `backend/build/lambda/policies`, and `contracts/mocks` to `backend/build/lambda/contracts/mocks`. Rebuild after any source change before deploying.

## R4: measured seed data required

Install `infra/requirements.txt` in the environment used to run the seed script. `shapely` builds a 60 m home polygon and an actual 40 m buffer along the measured loop, preserving interior holes rather than filling the loop's interior. Home is the first loop point.

Create a private JSON file OUTSIDE the repository with this structure (replace all placeholders):

```json
{
  "elders": {
    "papa": {"loop": [["longitude", "latitude"], ["longitude", "latitude"], ["longitude", "latitude"]], "usual_walk_min": 35},
    "papa-demo": {"loop": [["longitude", "latitude"], ["longitude", "latitude"], ["longitude", "latitude"]], "usual_walk_min": 35}
  },
  "responders": [
    {"user_id": "priya", "name": "Priya", "role": "daughter", "phone_e164": "<from Subhash>", "cognito_sub": "<Cognito sub>"},
    {"user_id": "sharma-ji", "name": "Sharma-ji", "role": "neighbour", "phone_e164": "<from Subhash>", "cognito_sub": "<Cognito sub>"},
    {"user_id": "guard-1", "name": "Guard", "role": "guard", "phone_e164": "<from Subhash>", "cognito_sub": "<Cognito sub>"}
  ]
}
```

Sinchana supplies the campus loop; the family/team must confirm the Mahanagar loop. No real campus coordinates or phone numbers were available in the scaffold. The examples above are format placeholders, not usable coordinates.

```powershell
python scripts/seed_demo.py --config <private.json> --dry-run
$env:AWS_DEFAULT_REGION = 'ap-south-1'
$env:TABLE_NAME = 'RaastaTable'
$env:GEOFENCE_COLLECTION = 'raasta-geofences'
python scripts/seed_demo.py --config <private.json>
```

Seed writes preserve existing profiles, live incidents, responder records and edited memory facts. Geofences are upserted. Correct existing profile/responder values deliberately if measured loops or contact details change after the initial seed.

## Integration notes for teammates

- Geofences are `papa-home`, `papa-corridor`, `papa-demo-home`, `papa-demo-corridor` because both elders share one collection. The event handler ignores fences belonging to the other elder. Device IDs are `papa` / `papa-demo`.
- ASK_PAPA events include `incident_id`, required to start the existing workflow, in addition to the contract's elder/action/budget/walk fields.
- The authenticated `/elder/status?elder=papa-demo` route remains available. Added public `GET /sim/status` serves the same coordinate-free status shape fixed to papa-demo, so the zero-login simulator can poll without making the real family's status public. Sinchana should use this endpoint for S3. `/sim/ping` always ignores client-supplied elder IDs.
- Replay simulations with increasing timestamps. Old/duplicate samples are ignored. The public simulator represents a single shared demo elder, not isolated sessions for concurrent visitors.
- Chaithanya can use `rescue.location(elder_id, principal)` after an appropriate Cedar authorization for the calling principal; Saathi's separate GetDirectionsHome action remains in Chaithanya's scope.
- Fake voice/push remain the default until G5. CDK accepts `-c voiceFake=false -c pushFake=false` after Chaithanya implements and validates the real providers.
- Coordinate reads, GPS closure, paging, responder proximity and admin closure write Cedar decisions to audit. Admin reasons are retained in audit and incident history.

## R7: pending external gates

G2 (Subhash deploy and Cognito/runtime secrets) and G3 (real measured data seeded) are not complete on the gate board. G6 additionally requires G5 (Chaithanya's real voice/push). Do not tick G3/G4/G6 from these local checks.

After those prerequisites: rebuild, have Subhash deploy with `-c useMocks=false`, use increasing simulator timestamps, verify the Step Functions transitions and audit records, then test OwnTracks with the phone locked. Confirm the real wrist call and the debounced home closure before marking the live gates.

AWS geometry reference used for the buffer implementation: https://docs.aws.amazon.com/location/latest/developerguide/geofence-components.html
