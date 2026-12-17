# Raasta: rules for every Claude Code agent on this team

You are helping one of four teammates build **Raasta** for Winter Hacks 2026 (deadline Sunday Dec 20, 10 PM IST). Read these before doing anything:

1. `docs/BLUEPRINT_v2.md` what we are building and why.
2. `contracts/CONTRACT.md` the API, events, DynamoDB schema and Python interfaces. **Code against it exactly.**
3. `TEAM_PLAN.md` who owns what. Only change files your human owns, unless they say otherwise.
4. `docs/STATUS.md` the gate board. Gates tell you when someone else's work is ready.

## Waiting on someone else (important)

Before starting any task marked **"needs Gx"**, run `git pull --rebase origin main` and read `docs/STATUS.md`. If gate Gx is not ✅:

1. Tell your human, word for word in this format:
   **"⏸ Now wait for <owner> to finish <gate id: gate name> before continuing <your task id>. Meanwhile I'll do <the parallel task named in TEAM_PLAN.md>."**
2. Do that parallel task instead (mocks, tests, fake mode). Never block idle and never build someone else's part.
3. When you finish a gate you own: tick it in `docs/STATUS.md` (✅ + time + one-line note, e.g. the URL), commit, push, and tell your human: **"✅ G<n> done. Tell <names who wait on it> to pull."**

## Engineering rules

- Python 3.12, FastAPI on Lambda (Mangum). Next.js (App Router, TypeScript) for web.
- **The model chooses words; code decides actions.** Never let a model output decide who is paged, whether location is shown, or whether an incident closes.
- Every location read, incident close, page and agent tool call goes through `raasta.authz.authorize(...)` and is written with `raasta.store.write_audit(...)`.
- Only `raasta/handlers/geofence_event.py` may use `HOME_ENTER_CONFIRMED`. A test enforces this.
- Never put secrets in code or `.env` files that get committed. Runtime secrets live in Secrets Manager `raasta/runtime`.
- Keep responses identical to `contracts/mocks/*.json`. Need a new field? Add it as optional and update the mock + CONTRACT.md in the same PR.
- Before every push: `cd backend && pytest -q` must pass (and `npm run build` in `web/` if you touched it).
- Branch per person: `rohan/*`, `chaithanya/*`, `sinchana/*`, `subhash/*`. Small PRs to `main`, merge after tests pass. Pull `main` often.
- No silent fallbacks: if Bedrock or Twilio fails, return a clear error the UI can show (`llm_unavailable`, `call_failed`), never a made-up answer.

## Local dev

```bash
cd backend && python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
pytest -q
USE_MOCKS=true uvicorn raasta.api:app --reload --port 8002
```
