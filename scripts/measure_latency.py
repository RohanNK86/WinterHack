#!/usr/bin/env python3
"""U6 / gate G10: measure Raasta's real latency and write docs/measured-latency.md.

Three sources, all real, nothing asserted:
  1. HTTP round trips to POST /sim/ping (simulator device `papa-demo`, a point inside its home geofence).
  2. CloudWatch metrics in namespace `Raasta` (contracts/CONTRACT.md section 7), emitted by the code
     during real runs: PingToBudgetMs, AskPapaToRingSeconds, EscalationToResponderRingSeconds,
     HomeEnterToClosedSeconds.
  3. Step Functions history of recent `raasta-escalation` runs: time spent in each stage.

Usage (after the dusk shoot / a few simulator runs):
  python3 scripts/measure_latency.py --api https://xxxx.execute-api.ap-south-1.amazonaws.com \
      --lat 12.9716 --lon 77.5946 --pings 30 --hours 24
Needs: boto3 and AWS credentials for the deployed account.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "measured-latency.md"
NAMESPACE = "Raasta"
METRICS = [
    ("PingToBudgetMs", "GPS ping received → risk budget stored", "ms"),
    ("AskPapaToRingSeconds", "ASK_PAPA decided → Papa's watch rings", "s"),
    ("EscalationToResponderRingSeconds", "Escalation stage entered → responder's phone rings", "s"),
    ("HomeEnterToClosedSeconds", "Location Service home ENTER → incident closed (incl. 60 s debounce)", "s"),
]


def pct(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    values = sorted(values)
    k = (len(values) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def http_pings(api: str, lat: float, lon: float, n: int) -> list[float]:
    times = []
    for i in range(n):
        body = json.dumps({"lat": lat, "lon": lon, "tst": int(time.time())}).encode()
        req = urllib.request.Request(f"{api.rstrip('/')}/sim/ping", data=body, method="POST",
                                     headers={"content-type": "application/json"})
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=15) as r:
            r.read()
        times.append((time.perf_counter() - t0) * 1000)
        time.sleep(1.1)  # stay under the 5 rps sim throttle and keep pings realistic
    return times


def cloudwatch(region: str, hours: int) -> dict[str, dict]:
    cw = boto3.client("cloudwatch", region_name=region)
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)
    queries = []
    for i, (name, _, _) in enumerate(METRICS):
        for stat in ("SampleCount", "p50", "p95", "Maximum"):
            queries.append({
                "Id": f"m{i}_{stat.lower()}",
                "MetricStat": {
                    "Metric": {"Namespace": NAMESPACE, "MetricName": name,
                               "Dimensions": [{"Name": "Service", "Value": "raasta"}]},
                    "Period": hours * 3600, "Stat": stat,
                },
            })
    res = cw.get_metric_data(MetricDataQueries=queries, StartTime=start, EndTime=end)
    by_id = {r["Id"]: (r["Values"][0] if r["Values"] else None) for r in res["MetricDataResults"]}
    return {
        name: {s: by_id.get(f"m{i}_{s.lower()}") for s in ("SampleCount", "p50", "p95", "Maximum")}
        for i, (name, _, _) in enumerate(METRICS)
    }


def escalation_stages(region: str, max_runs: int) -> list[dict]:
    sfn = boto3.client("stepfunctions", region_name=region)
    sts = boto3.client("sts", region_name=region)
    account = sts.get_caller_identity()["Account"]
    arn = f"arn:aws:states:{region}:{account}:stateMachine:raasta-escalation"
    runs = sfn.list_executions(stateMachineArn=arn, maxResults=max_runs).get("executions", [])
    out = []
    for run in runs:
        events = sfn.get_execution_history(executionArn=run["executionArn"], maxResults=1000)["events"]
        entered = [(e["stateEnteredEventDetails"]["name"], e["timestamp"]) for e in events
                   if e["type"] == "TaskStateEntered"]
        stages = []
        for idx, (name, ts) in enumerate(entered):
            nxt = entered[idx + 1][1] if idx + 1 < len(entered) else (run.get("stopDate") or datetime.now(timezone.utc))
            stages.append(f"{name} {(nxt - ts).total_seconds():.0f}s")
        total = ((run.get("stopDate") or datetime.now(timezone.utc)) - run["startDate"]).total_seconds()
        out.append({"started": run["startDate"].astimezone(timezone(timedelta(hours=5, minutes=30))).strftime("%a %H:%M IST"),
                    "status": run["status"], "total_s": total, "stages": " → ".join(stages)})
    return out


def fmt(v, unit):
    return "—" if v is None or v != v else (f"{v:.0f} ms" if unit == "ms" else f"{v:.1f} s")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", required=True, help="ApiUrl from docs/STATUS.md")
    ap.add_argument("--lat", type=float, required=True, help="a point inside papa-demo's HOME geofence")
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--pings", type=int, default=30)
    ap.add_argument("--hours", type=int, default=24, help="CloudWatch window")
    ap.add_argument("--runs", type=int, default=5, help="recent escalation runs to break down")
    ap.add_argument("--region", default="ap-south-1")
    a = ap.parse_args()

    print(f"HTTP: {a.pings} pings to /sim/ping ...")
    http = http_pings(a.api, a.lat, a.lon, a.pings)
    print("CloudWatch metrics ...")
    cwm = cloudwatch(a.region, a.hours)
    print("Step Functions runs ...")
    runs = escalation_stages(a.region, a.runs)

    now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%a %d %b %Y, %H:%M IST")
    lines = [
        "# Measured latency",
        "",
        f"Measured {now} on the deployed stack in `{a.region}` by `scripts/measure_latency.py`. "
        "Numbers come from real requests, CloudWatch metrics emitted by the running code, and Step Functions history. "
        "Nothing here is estimated.",
        "",
        "## End to end",
        "",
        "| What | Samples | p50 | p95 | Max |",
        "|---|---|---|---|---|",
        f"| HTTP round trip, `POST /sim/ping` from this laptop | {len(http)} | {fmt(pct(http, 50), 'ms')} | "
        f"{fmt(pct(http, 95), 'ms')} | {fmt(max(http) if http else None, 'ms')} |",
    ]
    for name, label, unit in METRICS:
        m = cwm[name]
        lines.append(f"| {label} (`{name}`) | {int(m['SampleCount'] or 0)} | {fmt(m['p50'], unit)} | "
                     f"{fmt(m['p95'], unit)} | {fmt(m['Maximum'], unit)} |")
    lines += ["", "## Recent escalation runs (time spent in each stage)", "",
              "| Started | Status | Total | Stages |", "|---|---|---|---|"]
    lines += [f"| {r['started']} | {r['status']} | {r['total_s']:.0f} s | {r['stages']} |" for r in runs] or ["| — | — | — | — |"]
    lines += ["", "Stage timeouts are the demo values (`-c demo=true`: 45 s per stage). Production values are 180 s.",
              f"HTTP mean {statistics.mean(http):.0f} ms over {len(http)} pings." if http else ""]
    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
