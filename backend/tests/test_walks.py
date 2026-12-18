"""Evening walk metrics from synthetic tracks, with local DynamoDB and Cedar checks."""

import importlib.util
import json
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import Mock

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from raasta import authz, rescue, sim, store, walks
from raasta.api import app
from raasta.handlers import geofence_event, weekly_report
from raasta.memory import IST

ROOT = Path(__file__).resolve().parents[2]
HOME = (13.03123, 77.56567)
START = datetime(2026, 12, 14, 17, 5, tzinfo=IST)


def fix(x, y, seconds, acc=6):
    return {"at": (START + timedelta(seconds=seconds)).isoformat(),
            "lat": HOME[0] + y / 111_320, "lon": HOME[1] + x / 108_445, "acc": acc}


def summary(points, inside=lambda lat, lon: True):
    return walks.summarize_walk(points, HOME, inside, START + timedelta(seconds=50))


def test_clean_loop_metrics():
    points = [fix(x, y, i * 30) for i, (x, y) in enumerate([(0, 0), (100, 0), (100, 100), (0, 100), (0, 0)])]
    row = summary(points[::-1])
    assert row["path_pattern"] == "direct"
    assert row["is_usual_loop"] and row["corridor_fraction"] == 1
    assert row["stops"] == []
    assert row["duration_min"] == 2
    assert row["distance_m"] == pytest.approx(400, abs=1)
    assert row["speed_m_per_min"] == pytest.approx(200, abs=1)
    assert row["max_distance_from_home_m"] == pytest.approx(141, abs=1)


@pytest.mark.parametrize(("expected", "path", "step"), [
    ("pacing", [(0, 0), (80, 0)] * 3, 20),
    ("lapping", [(0, 0), (100, 0), (100, 100), (0, 100)] * 2 + [(0, 0)], 45),
    ("random", [(0, 0), (150, 30), (100, -80), (220, -40), (170, 160), (400, 0)], 30),
])
def test_path_pattern(expected, path, step):
    row = summary([fix(x, y, i * step) for i, (x, y) in enumerate(path)],
                  lambda lat, lon: expected != "random" or lon <= HOME[1])
    assert row["path_pattern"] == expected
    assert row["is_usual_loop"] is (expected != "random")


def test_one_loop_and_stationary_revisits_do_not_count_as_lapping():
    points = [fix(x, y, i * 60) for i, (x, y) in enumerate([
        (0, 0), (100, 0), (100, 100), (0, 100), (0, 0), (0, 0), (0, 0),
    ])]
    assert summary(points)["path_pattern"] == "direct"


@pytest.mark.parametrize(("seconds", "x", "count"), [(90, 120, 1), (40, 120, 0), (90, 15, 0), (180, 120, 0)])
def test_stop_duration_home_boundary_and_sampling_gap(seconds, x, count):
    points = [fix(0, 0, 0), fix(x, 3, 60), fix(x + 3, 3, 60 + seconds), fix(250, 40, 90 + seconds)]
    stops = summary(points)["stops"]
    assert len(stops) == count
    if stops:
        assert stops[0] == {
            "start_at": points[1]["at"], "duration_s": 90, "minutes_from_sunset": pytest.approx(1 / 6),
            "lat": round(points[1]["lat"], 3), "lon": round(points[1]["lon"], 3),
        }


def test_accuracy_filter_applies_before_all_calculations():
    points = [fix(0, 0, 0), fix(6000, 0, 15, acc=51), fix(100, 0, 60, acc=50), fix(0, 0, 120)]
    row = summary(points, lambda lat, lon: lon < 77.57)
    assert row["is_usual_loop"] and row["corridor_fraction"] == 1
    assert row["distance_m"] == pytest.approx(200, abs=1)
    assert row["max_distance_from_home_m"] == pytest.approx(100, abs=1)
    assert summary([points[1], points[2]]) is None


def test_usual_loop_cutoff():
    pings = [fix(x, 0, i * 30) for i, x in enumerate((0, 60, 120, 180, 240))]
    row = summary(pings, lambda lat, lon: lon <= pings[3]["lon"])
    assert row["corridor_fraction"] == 0.8 and row["is_usual_loop"]
    assert not summary(pings, lambda lat, lon: lon < pings[3]["lon"])["is_usual_loop"]


def report_rows(latest, latest_usual=3, current_minutes=23):
    rows = []
    for week in range(4):
        for day in range(3):
            started = datetime.combine(latest - timedelta(weeks=3 - week) + timedelta(days=day), time(0, 15), IST)
            stop = {"start_at": (started + timedelta(minutes=1)).isoformat(), "duration_s": 90,
                    "minutes_from_sunset": 0.5 if week == 3 else None, "lat": 13.04567, "lon": 77.12345}
            rows.append({
                "SK": f"WALK#{started.astimezone(UTC).isoformat()}",
                "duration_min": 20 if week < 3 else current_minutes,
                "speed_m_per_min": 50, "is_usual_loop": week < 3 or day < latest_usual,
                "stops": [stop] * (3 if week == 3 else 1), "max_distance_from_home_m": 275,
                "path_pattern": "direct" if week < 3 else "lapping", "seeded": week == 0,
                "lat": 41.123456, "lon": 59.876543,
            })
    return rows


def test_report_aggregates_ist_weeks_and_rounds_recent_stops():
    latest = date(2026, 12, 14)
    report = walks.build_report("papa", report_rows(latest), latest)
    last = report["weeks"][-1]
    assert last == {
        "week_start": "2026-12-14", "walks": 3, "usual_loops": 3, "median_loop_min": 23,
        "median_speed_m_per_min": 50, "stops_total": 9, "stops_after_sunset": 9,
        "max_distance_from_home_m": 275, "patterns": {"direct": 0, "pacing": 0, "lapping": 3, "random": 0},
    }
    assert report["weeks"][0]["stops_after_sunset"] == 0
    assert report["has_seeded_data"] and len(report["recent_stops"]) == 5
    assert all((s["lat"], s["lon"]) == (13.046, 77.123) for s in report["recent_stops"])
    assert "41.123456" not in json.dumps(report)
    assert report["flags"][0] == "Loop time 15% longer than his previous 3 weeks."
    assert "Stops rose to 9" in report["flags"][1]
    assert all(word not in " ".join(report["flags"]).lower() for word in ("diagnos", "decline", "dementia"))
    one_week = walks.build_report("papa", report_rows(latest), latest, weeks=1)
    assert one_week["weeks"] == [last] and one_week["flags"] == report["flags"]


def test_inadequate_sample_and_subthreshold_loop_time():
    latest = date(2026, 12, 14)
    assert walks.build_report("papa", report_rows(latest, latest_usual=2), latest)["flags"] == []
    report = walks.build_report("papa", report_rows(latest, current_minutes=22.9), latest)
    assert len(report["flags"]) == 1 and report["flags"][0].startswith("Stops")
    rows = report_rows(latest)
    rows[0]["is_usual_loop"] = False
    assert walks.build_report("papa", rows, latest)["flags"] == []


@pytest.fixture
def table(monkeypatch):
    monkeypatch.setenv("USE_MOCKS", "false")
    monkeypatch.setenv("AUTHZ_ENGINE", "local")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("TABLE_NAME", "RaastaTable")
    monkeypatch.setenv("GEOFENCE_COLLECTION", "fences")
    store.table.cache_clear()
    with mock_aws():
        boto3.client("dynamodb").create_table(
            TableName="RaastaTable", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": name, "AttributeType": "S"} for name in ("PK", "SK")],
        )
        store.update_profile("papa", inside_home=True, home_lat=HOME[0], home_lon=HOME[1])
        yield store.table()
    store.table.cache_clear()


def test_mock_route_shape(monkeypatch):
    monkeypatch.setenv("USE_MOCKS", "true")
    payload = json.loads((ROOT / "contracts/mocks/walk_report.json").read_text())
    response = TestClient(app).get("/reports/walks")
    assert response.status_code == 200 and response.json() == payload
    assert len(payload["weeks"]) == 4 and payload["has_seeded_data"]


def test_live_route_family_access_is_audited(table, monkeypatch):
    http = TestClient(app)
    assert http.get("/reports/walks").status_code == 401
    for role, code in [("Neighbour", 403), ("Guard", 403), ("Family", 200)]:
        identity = authz.Principal("Responder", role.lower(), (role,))
        monkeypatch.setattr(rescue, "identity", lambda request: identity)
        response = http.get("/reports/walks?weeks=2&elder=papa")
        assert response.status_code == code
    report = response.json()
    assert len(report["weeks"]) == 2 and report["weeks"][-1]["median_loop_min"] is None
    assert report["recent_stops"] == [] and not report["has_seeded_data"]
    assert http.get("/reports/walks?weeks=0").status_code == 422
    audits = store.query_rows("papa", "AUDIT#")
    assert sorted(r["decision"] for r in audits) == ["ALLOW", "DENY", "DENY"]
    assert all(r["action"] == "ReadMemoryBook" for r in audits)


def test_record_reads_only_walk_pings_and_saves_365_day_summary(table, monkeypatch):
    now = datetime.now(UTC).replace(microsecond=0)
    started, ended = (now - timedelta(minutes=10)).timestamp(), (now - timedelta(minutes=4)).timestamp()
    for seconds, lon in [(-1, 78.1), (0, 77.567), (360, HOME[1]), (361, 78.1)]:
        store.put_ping("papa", sim.iso(started + seconds), HOME[0], lon, acc=10)
    location = Mock()
    location.get_geofence.return_value = {"Geometry": {"Polygon": [[[77, 13], [78, 13], [78, 14], [77, 14]]]}}
    monkeypatch.setattr(boto3, "client", lambda *args, **kwargs: location)
    for _ in range(2):
        walks.record_walk("papa", sim.iso(started), sim.iso(ended))
    row, = store.get_walks("papa")
    assert row["SK"] == f"WALK#{sim.iso(started)}" and row["ttl"] == started + 365 * 86400
    assert row["duration_min"] == 6 and row["max_distance_from_home_m"] < 160
    assert "lat" not in row and "lon" not in row


def test_record_failure_never_blocks_home_closure(table, monkeypatch, caplog):
    start = datetime.now(UTC).timestamp() - 600
    entry = start + 300
    store.update_profile("papa", inside_home=False, walk_started_at=sim.iso(start), home_enter_pending_at=sim.iso(entry))
    store.create_incident("papa", "inc-walk")
    monkeypatch.setattr(sim, "emit", Mock())

    def fail(elder, started_at, ended_at):
        assert (elder, started_at, ended_at) == ("papa", sim.iso(start), sim.iso(entry))
        assert store.get_profile(elder)["inside_home"]
        assert store.get_incident(elder, "inc-walk")["status"] == "CLOSED"
        raise RuntimeError("metrics write failed")

    monkeypatch.setattr(walks, "record_walk", fail)
    assert geofence_event.confirm_home("papa", entry + 61, True)
    assert "Walk summary failed" in caplog.text


def test_seed_writes_only_walk_rows_and_preserves_an_existing_record(table):
    spec = importlib.util.spec_from_file_location("seed_walks", ROOT / "scripts/seed_demo.py")
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    today = datetime.now(IST).date()
    started, sample = next(seed.sample_walks(today))
    live = {k: v for k, v in sample.items() if k != "seeded"}
    assert store.put_walk("papa", started, live)
    assert seed.seed_walks(today) == {"papa": 27, "papa-demo": 28}
    assert seed.seed_walks(today) == {"papa": 0, "papa-demo": 0}
    assert store.get_walks("papa")[0].get("seeded") is None
    assert all(r["seeded"] for r in store.get_walks("papa-demo"))
    assert len(table.scan()["Items"]) == 57  # 56 walks and the original profile


def test_weekly_email_keeps_the_walk_section_when_no_questions():
    latest = date(2026, 12, 14)
    report = walks.build_report("papa", report_rows(latest), latest)
    text = weekly_report.email_text({"total_questions": 0, "week_start": latest.isoformat(),
                                     "disclaimer": walks.DISCLAIMER, "walk_metrics": report}, None)
    assert "did not ask" in text and "Evening walks" in text and "Includes demo data" in text
    assert "Median usual loop time: 23 min" in text and "Median over the previous three weeks: 20 min" in text
    assert "Stops: 9 (9 recorded after sunset)" in text and "lapping 3" in text and walks.DISCLAIMER in text


def test_weekly_walk_only_model_gets_aggregates_and_uses_grounded_numbers(table, monkeypatch):
    now = datetime.now(IST).date()
    started = datetime.combine(now - timedelta(days=2), time(17, 5), IST).isoformat()
    sample = report_rows(now)[-1]
    store.put_walk("papa", started, {k: v for k, v in sample.items() if k != "SK"})
    bedrock = Mock()
    bedrock.converse.return_value = {
        "stopReason": "end_turn", "output": {"message": {"content": [{"text": "The median loop time was 23 minutes."}]}},
    }
    factory = boto3.client
    monkeypatch.setattr(boto3, "client", lambda name, *a, **k: bedrock if name == "bedrock-runtime" else factory(name, *a, **k))
    monkeypatch.setenv("BEDROCK_MODEL_ID", "demo")
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "demo")
    send = Mock()
    monkeypatch.setattr(weekly_report, "send", send)
    weekly_report.handler({}, None)
    data, written = send.call_args.args
    assert written == "The median loop time was 23 minutes."
    prompt = json.loads(bedrock.converse.call_args.kwargs["messages"][0]["content"][0]["text"])
    assert prompt["walk_metrics"]["weeks"][-1]["median_loop_min"] == 23
    assert "recent_stops" not in prompt["walk_metrics"] and "13.04567" not in json.dumps(prompt)
    bedrock.converse.return_value["output"]["message"]["content"][0]["text"] = "The median was 23.5 minutes."
    assert weekly_report.summary(data) is None


def test_walks_module_does_not_claim_home_proof():
    assert "HOME_ENTER_CONFIRMED" not in (ROOT / "backend/raasta/walks.py").read_text(encoding="utf-8")
