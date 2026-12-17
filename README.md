# Raasta

**A winter walk-home companion for a parent with early dementia.** A pocket phone is the brain, a ₹1,500 Fire-Boltt Bluetooth-calling watch is what he notices, and AWS enforces the safety rules in code.

Winter Hacks 2026 · WeMakeDevs × AWS Builder Center.

- What and why: [`docs/BLUEPRINT_v2.md`](docs/BLUEPRINT_v2.md)
- Team plan, tasks and agent prompts: [`TEAM_PLAN.md`](TEAM_PLAN.md)
- API contract: [`contracts/CONTRACT.md`](contracts/CONTRACT.md)
- Gate board: [`docs/STATUS.md`](docs/STATUS.md)

## Four rules
1. **Winter Risk Budget**: only something unusual drains it; dusk, cold and fog make it drain faster. A normal walk never alerts (tested).
2. **Privacy lives in Cedar**: nobody sees Papa's location while he is home, and responders see it only once escalation reaches them.
3. **"Found" is proven by GPS**: "haan, theek hoon" never closes an alert; a debounced Location Service home ENTER does.
4. **Repeated questions become a pattern for his doctor**, timed against sunset.

## Quick start
```bash
cd backend && python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
pytest -q
USE_MOCKS=true uvicorn raasta.api:app --reload --port 8002
```

*Final README (judge-in-90-seconds, live URL, measured latency, limitations) is written on Sunday, task U7.*

Not a medical device or an emergency service. 112 is always shown.
