"""Rohan's live paths: moto persistence, real Cedar, and stubbed external side effects."""

import base64
import importlib.util
import json
from datetime import UTC, datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import boto3
import pytest
from botocore.exceptions import ClientError
from fastapi import HTTPException
from fastapi.testclient import TestClient
from moto import mock_aws

from raasta import authz, rescue, sim, store
from raasta.api import app
from raasta.handlers import escalation_notify, geofence_event

T = 1797528600


@pytest.fixture
def live(monkeypatch):
    for key, value in {
        "AWS_ACCESS_KEY_ID": "testing",
        "AWS_SECRET_ACCESS_KEY": "testing",
        "AWS_DEFAULT_REGION": "ap-south-1",
        "USE_MOCKS": "false",
        "AUTHZ_ENGINE": "local",
        "TABLE_NAME": "RaastaTable",
        "TRACKER_NAME": "tracker",
        "GEOFENCE_COLLECTION": "fences",
        "EVENT_BUS": "raasta",
        "VOICE_FAKE": "true",
        "PUSH_FAKE": "true",
    }.items():
        monkeypatch.setenv(key, value)
    store.table.cache_clear()
    clear_secret = sim.runtime_secret.cache_clear
    clear_secret()
    with mock_aws():
        boto3.client("dynamodb").create_table(
            TableName="RaastaTable",
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        for elder in ("papa", "papa-demo"):
            store.update_profile(
                elder,
                display_name="Papa",
                inside_home=True,
                inside_corridor=True,
                risk_budget=100,
                usual_walk_min=35,
                home_lat=26.88,
                home_lon=80.96,
                weather={"temp_c": 7.0, "visibility_m": 300, "sunset_utc": sim.iso(T - 600)},
            )
        geo = Mock()
        geo.batch_update_device_position.return_value = {"Errors": []}
        sfn, events = Mock(), Mock()
        events.put_events.return_value = {"FailedEntryCount": 0}
        original = boto3.client

        def client(name, *args, **kwargs):
            return {"location": geo, "stepfunctions": sfn, "events": events}.get(name) or original(
                name, *args, **kwargs
            )

        monkeypatch.setattr(boto3, "client", client)
        monkeypatch.setattr(sim, "geofence_membership", lambda *args: {"home": False, "corridor": True})
        yield TestClient(app), geo, sfn, events
    store.table.cache_clear()
    clear_secret()


def ping(t, **kw):
    return {"lat": 26.88, "lon": 80.96, "tst": t, **kw}


def opened(elder="papa"):
    store.update_profile(
        elder, inside_home=False, last_lat=26.88, last_lon=80.96, last_ping_at=sim.iso(T), walk_started_at=sim.iso(T)
    )
    store.create_incident(elder, "inc-test")
    store.add_notified(elder, "inc-test", "priya")
    store.set_task_token(elder, "inc-test", "token-1", "DAUGHTER")
    return store.get_incident(elder, "inc-test")


PRIYA = authz.Principal("Responder", "priya", ("Family", "FamilyAdmin"))


def test_store_floats_ttl_and_shared_reads(live):
    store.put_ping("papa", sim.iso(T), 26.88, 80.96, 2.5, 42)
    row = store.query_rows("papa", "PING#")[0]
    assert row["ttl"] == T + 7 * 86400
    assert float(row["acc"]) == 2.5
    for prefix in ("MEM#1", "Q#1", "RESP#1#priya"):
        store.table().put_item(Item={"PK": "ELDER#papa", "SK": prefix})
    assert (
        len(store.read_memory_book("papa"))
        == len(store.get_questions("papa"))
        == len(store.get_responders("papa"))
        == 1
    )


def test_normal_cold_foggy_walk_never_alerts(live):
    client, geo, _, events = live
    for i in range(71):
        response = client.post("/sim/ping", json=ping(T + i * 30))
        assert response.status_code == 200
        assert response.json()["risk_budget"] == 100
    assert geo.batch_update_device_position.call_count == 71
    assert events.put_events.call_count == 0


def test_off_route_escalates_once_within_six_minutes(live, monkeypatch):
    client, _, _, events = live
    monkeypatch.setattr(sim, "geofence_membership", lambda *args: {"home": False, "corridor": False})
    for i in range(15):
        response = client.post("/sim/ping", json=ping(T + i * 30))
        assert response.status_code == 200
    assert response.json()["risk_budget"] == 0
    details = [json.loads(c.kwargs["Entries"][0]["Detail"]) for c in events.put_events.call_args_list]
    assert [d["action"] for d in details] == ["NUDGE", "ASK_PAPA", "ESCALATE"]
    ask = details[1]
    assert ask["elder_id"] == "papa-demo" and ask["incident_id"]
    assert len(store.query_rows("papa-demo", "INC#")) == 1
    assert not store.get_active_incident("papa")


def test_owntracks_auth_and_array(live, monkeypatch):
    client, *_ = live
    monkeypatch.setattr(sim, "runtime_secret", lambda: {"device_key": "secret-device"})
    assert client.post("/gps/ping", json=ping(T)).status_code == 401
    auth = "Basic " + base64.b64encode(b"papa:secret-device").decode()
    response = client.post("/gps/ping", json={"_type": "location", **ping(T, batt=42)}, headers={"Authorization": auth})
    assert response.status_code == 200 and response.json() == []
    assert store.get_profile("papa")["battery_pct"] == 42
    assert client.post("/gps/ping", json=ping(T, lat=999), headers={"Authorization": auth}).status_code == 422
    assert client.post("/gps/ping", json={"_type": "transition"}, headers={"Authorization": auth}).json() == []


@pytest.mark.parametrize("body", [ping(T, lat=91), ping(T, lon=181), ping(-1), ping(T, batt=101)])
def test_invalid_sim_samples(live, body):
    assert live[0].post("/sim/ping", json=body).status_code == 422


def test_duplicate_and_old_samples_do_not_drain(live):
    client, geo, *_ = live
    client.post("/sim/ping", json=ping(T))
    client.post("/sim/ping", json=ping(T))
    client.post("/sim/ping", json=ping(T - 10))
    assert geo.batch_update_device_position.call_count == 1


def test_location_errors_are_not_success(live):
    client, geo, *_ = live
    geo.batch_update_device_position.return_value = {"Errors": [{"Error": {"Code": "x"}}]}
    assert client.post("/sim/ping", json=ping(T)).status_code == 502
    assert not store.query_rows("papa-demo", "PING#")


def test_accelerated_demo_uses_current_tracker_time_but_keeps_walk_time(live):
    client, geo, *_ = live
    before = datetime.now(UTC)
    future = before.timestamp() + 3600

    # Simulate the provider rejecting the exact condition that stopped Walk Papa.
    def update(**kwargs):
        assert kwargs["Updates"][0]["SampleTime"] <= datetime.now(UTC)
        return {"Errors": []}

    geo.batch_update_device_position.side_effect = update
    for offset in (0, 30, 60, 90):
        response = client.post("/sim/ping", json=ping(future + offset))
        assert response.status_code == 200
    sample_time = geo.batch_update_device_position.call_args.kwargs["Updates"][0]["SampleTime"]
    assert before <= sample_time <= datetime.now(UTC)
    profile = store.get_profile("papa-demo")
    assert sim.timestamp(profile["last_ping_at"]) == pytest.approx(future + 90, abs=1)
    assert sim.timestamp(profile["walk_started_at"]) == pytest.approx(future, abs=1)
    assert not store.get_profile("papa").get("last_ping_at")


def test_real_phone_tracker_keeps_device_sample_time(live):
    _, geo, *_ = live
    sim.ingest("papa", sim.Ping(**ping(T)))
    update = geo.batch_update_device_position.call_args.kwargs["Updates"][0]
    assert update["DeviceId"] == "papa"
    assert update["SampleTime"] == datetime.fromtimestamp(T, UTC)


def fence(event, at):
    geofence_event.handler(
        {"detail": {"DeviceId": "papa", "GeofenceId": "papa-home", "EventType": event, "SampleTime": sim.iso(at)}}, None
    )


def test_home_debounce_and_flapping(live):
    _, _, sfn, events = live
    opened()
    fence("ENTER", T)
    assert not geofence_event.confirm_home("papa", T + 59, True)
    fence("EXIT", T + 30)
    assert not geofence_event.confirm_home("papa", T + 90, True)
    fence("ENTER", T + 100)
    fence("ENTER", T + 110)
    assert geofence_event.confirm_home("papa", T + 160, True)
    assert store.get_incident("papa", "inc-test")["status"] == "CLOSED"
    assert json.loads(sfn.send_task_success.call_args.kwargs["output"]) == {"outcome": "HOME"}
    assert events.put_events.call_args.kwargs["Entries"][0]["DetailType"] == "Raasta.IncidentClosed"
    assert store.query_rows("papa", "AUDIT#")[0]["decision"] == "ALLOW"


def test_out_of_order_fences_ignored(live):
    opened()
    fence("ENTER", T + 100)
    fence("EXIT", T)
    assert store.get_profile("papa")["home_enter_pending_at"] == sim.iso(T + 100)


@pytest.mark.parametrize("status", ["ACTIVE_OUTSIDE_HOME", "WITH_RESPONDER"])
def test_home_closure_notifies_alerted_responders_once(live, monkeypatch, status):
    opened()
    store.update_incident("papa", "inc-test", status=status)
    store.add_notified("papa", "inc-test", "sharma-ji")
    saved_states = []

    def delivered(*args):
        profile = store.get_profile("papa")
        saved_states.append((store.get_incident("papa", "inc-test")["status"],
                             profile["inside_home"], profile["active_incident_id"]))

    alert = Mock(side_effect=delivered)
    monkeypatch.setattr(sim.push, "family_alert", alert)
    fence("ENTER", T)
    assert not geofence_event.confirm_home("papa", T + 59, True)
    alert.assert_not_called()
    assert geofence_event.confirm_home("papa", T + 60, True)
    alert.assert_called_once_with(
        "papa", ["priya", "sharma-ji"], "Papa is home",
        "GPS confirmed Papa is home. This incident is closed.", "/home",
    )
    assert saved_states == [("CLOSED", True, None)]
    assert not geofence_event.confirm_home("papa", T + 90, True)
    assert alert.call_count == 1
    audit = [row for row in store.query_rows("papa", "AUDIT#") if row["action"] == "NotifyFamily"]
    assert len(audit) == 1 and audit[0]["decision"] == "ALLOW"
    assert audit[0]["principal"] == "System::geofence-handler"


def test_home_push_failure_keeps_incident_closed(live, monkeypatch, caplog):
    opened()
    alert = Mock(side_effect=RuntimeError("private provider endpoint"))
    monkeypatch.setattr(sim.push, "family_alert", alert)
    fence("ENTER", T)
    assert geofence_event.confirm_home("papa", T + 60, True)
    incident = store.get_incident("papa", "inc-test")
    assert incident["status"] == "CLOSED"
    assert store.get_profile("papa")["inside_home"]
    assert store.get_profile("papa")["active_incident_id"] is None
    assert any(row["event"] == "DELIVERY_FAILED" for row in incident["timeline"])
    assert "private provider endpoint" not in caplog.text + json.dumps(incident["timeline"])
    assert json.loads(live[2].send_task_success.call_args.kwargs["output"]) == {"outcome": "HOME"}
    assert live[3].put_events.call_args.kwargs["Entries"][0]["DetailType"] == "Raasta.IncidentClosed"


def test_home_push_cedar_denial_is_audited_without_blocking_closure(live, monkeypatch):
    opened()
    authorize = authz.authorize

    def deny_notification(principal, action, resource_type, resource_id, ctx):
        if action == "NotifyFamily":
            return authz.Decision(False, (), "local")
        return authorize(principal, action, resource_type, resource_id, ctx)

    monkeypatch.setattr(authz, "authorize", deny_notification)
    alert = Mock()
    monkeypatch.setattr(sim.push, "family_alert", alert)
    fence("ENTER", T)
    assert geofence_event.confirm_home("papa", T + 60, True)
    alert.assert_not_called()
    assert store.get_profile("papa")["inside_home"]
    assert store.get_incident("papa", "inc-test")["status"] == "CLOSED"
    audit = [row for row in store.query_rows("papa", "AUDIT#") if row["action"] == "NotifyFamily"]
    assert len(audit) == 1 and audit[0]["decision"] == "DENY"


@pytest.mark.parametrize("has_incident", [False, True])
def test_home_confirmation_without_alerted_responders_sends_no_push(live, monkeypatch, has_incident):
    if has_incident:
        opened()
        store.update_incident("papa", "inc-test", notified=[])
    alert = Mock()
    monkeypatch.setattr(sim.push, "family_alert", alert)
    fence("ENTER", T)
    assert geofence_event.confirm_home("papa", T + 60, True)
    alert.assert_not_called()


def test_status_is_private_and_tokens_never_exposed(live):
    client, *_ = live
    opened("papa-demo")
    assert client.get("/elder/status").status_code == 401
    body = client.get("/sim/status").json()
    assert body["elder_id"] == "papa-demo"
    assert "last_lat" not in json.dumps(body) and "token-1" not in json.dumps(body)


def test_location_cedar_denial_is_audited(live):
    _client, geo, *_ = live
    with pytest.raises(HTTPException) as e:
        rescue.location("papa", PRIYA)
    assert e.value.status_code == 403 and "no-location-at-home" in e.value.detail["policy"]
    geo.calculate_route.assert_not_called()
    assert store.query_rows("papa", "AUDIT#")[0]["decision"] == "DENY"


def test_live_location_and_route(live, monkeypatch):
    _, geo, *_ = live
    monkeypatch.setenv("PLACE_INDEX", "places")
    monkeypatch.setenv("ROUTE_CALCULATOR", "routes")
    opened()
    geo.search_place_index_for_position.return_value = {"Results": [{"Place": {"Label": "Mahanagar"}}]}
    geo.calculate_route.return_value = {
        "Summary": {"Distance": 1.2, "DurationSeconds": 900},
        "Legs": [{"Geometry": {"LineString": [[80.96, 26.88], [80.961, 26.881]]}}],
    }
    result = rescue.location("papa", PRIYA)
    assert result["place"] == "Mahanagar" and result["route_home"]["distance_m"] == 1200
    assert geo.calculate_route.call_args.kwargs["TravelMode"] == "Walking"


@pytest.mark.parametrize("outcome", ["ACCEPT", "DECLINE"])
def test_response_never_closes(live, outcome):
    opened()
    rescue.respond("papa", {"incident_id": "inc-test"}, PRIYA, outcome)
    assert store.get_incident("papa", "inc-test")["status"] == "ACTIVE_OUTSIDE_HOME"
    with pytest.raises(HTTPException) as e:
        rescue.respond("papa", {"incident_id": "inc-test"}, PRIYA, outcome)
    assert e.value.status_code == 409
    assert live[2].send_task_success.call_count == 1


def test_two_responders_only_one_consumes_token(live):
    opened()

    def consume(_):
        try:
            store.claim_token("papa", "inc-test", "token-1", "token-1")
            return True
        except ClientError:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(consume, range(2))) == [False, True]


def test_near_responder_stops_paging_and_admin_reason_closes(live):
    opened()
    body = {"incident_id": "inc-test", "lat": 26.88, "lon": 80.96}
    rescue.respond("papa", body, PRIYA, "WITH_RESPONDER")
    assert store.get_active_incident("papa")["status"] == "WITH_RESPONDER"
    store.set_task_token("papa", "inc-test", "token-2", "WITH_RESPONDER")
    rescue.respond("papa", {"incident_id": "inc-test", "reason": "At hospital with family"}, PRIYA, "ADMIN_CLOSED")
    assert store.get_incident("papa", "inc-test")["reason"] == "At hospital with family"
    assert not store.get_active_incident("papa")


@pytest.mark.parametrize(
    "principal,lat,lon", [(PRIYA, 26.89, 80.96), (authz.Principal("Responder", "stranger"), 26.88, 80.96)]
)
def test_distant_or_unnotified_responder_denied(live, principal, lat, lon):
    opened()
    with pytest.raises(HTTPException) as e:
        rescue.respond("papa", {"incident_id": "inc-test", "lat": lat, "lon": lon}, principal, "WITH_RESPONDER")
    assert e.value.status_code == 403
    live[2].send_task_success.assert_not_called()


def test_admin_cannot_close_before_with_responder(live):
    opened()
    with pytest.raises(HTTPException) as e:
        rescue.respond("papa", {"incident_id": "inc-test", "reason": "Fine"}, PRIYA, "ADMIN_CLOSED")
    assert e.value.status_code == 403


def test_escalation_fake_calls_and_waits(live):
    opened()
    store.table().put_item(Item={"PK": "ELDER#papa", "SK": "RESP#01#priya", "role": "daughter", "name": "Priya"})
    escalation_notify.handler(
        {"elder_id": "papa", "incident_id": "inc-test", "stage": "DAUGHTER", "token": "stage-token"}, None
    )
    inc = store.get_active_incident("papa")
    assert inc["current_task_token"] == "stage-token" and inc["notified"] == ["priya"]
    assert store.query_rows("papa", "AUDIT#")[0]["action"] == "NotifyFamily"
    escalation_notify.handler(
        {"elder_id": "papa", "incident_id": "inc-test", "stage": "WITH_RESPONDER", "token": "wait-token"}, None
    )
    assert store.get_active_incident("papa")["current_task_token"] == "wait-token"


def test_silent_phone_drains_without_new_ping(live):
    opened()
    sim.tick_silent("papa", T + 11 * 60)
    p = store.get_profile("papa")
    assert p["risk_budget"] == 0 and p["ask_sent"]
    assert p["last_ping_at"] == sim.iso(T)
    assert store.get_active_incident("papa")


def test_caller_cannot_forge_identity(live):
    assert (
        live[0]
        .post(
            "/incident/respond",
            json={"incident_id": "inc-test", "action": "ACCEPT"},
            headers={"Authorization": "Bearer forged", "x-user": "priya"},
        )
        .status_code
        == 401
    )


def test_seed_is_idempotent_and_polygons_contain_home(live, monkeypatch):
    path = Path(__file__).resolve().parents[2] / "scripts/seed_demo.py"
    spec = importlib.util.spec_from_file_location("seed_demo", path)
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    config = {
        "elders": {
            e: {
                "loop": [[80.96, 26.88], [80.964, 26.88], [80.964, 26.884], [80.96, 26.884]],
                "phone_e164": "+918888888888",
            }
            for e in ("papa", "papa-demo")
        },
        "responders": [
            {"user_id": u, "name": u, "role": r, "phone_e164": "+919999999999", "cognito_sub": u + "-sub"}
            for u, r in [("priya", "daughter"), ("sharma-ji", "neighbour"), ("guard-1", "guard")]
        ],
    }
    seed.seed(config)
    store.update_profile("papa", risk_budget=12)
    seed.seed(config)
    assert store.get_profile("papa")["risk_budget"] == 12
    assert store.get_profile("papa")["phone_e164"] == "+918888888888"
    assert len(store.read_memory_book("papa")) == 3
    assert len(store.get_responders("papa")) == 3
    # Re-seeding applies changed responder details (a different person plays Sharma-ji for the shoot).
    config["responders"][1]["phone_e164"] = "+917777777777"
    seed.seed(config)
    responders = {r["user_id"]: r for r in store.get_responders("papa")}
    assert responders["sharma-ji"]["phone_e164"] == "+917777777777"
    assert len(responders) == 3
    shapes = seed.polygons(config["elders"]["papa"]["loop"])
    assert sim.in_polygon(80.96, 26.88, shapes["home"][0])
    assert seed.seed(config, dry_run=True)["geofences"] == 4


def test_workflow_accept_extended_for_all_stages():
    text = (Path(__file__).resolve().parents[2] / "infra/statemachine/escalation.asl.json").read_text()
    import re

    asl = json.loads(re.sub(r"\$\{(?:AskPapaTimeout|StageTimeout|OnTheWayTimeout|RepeatTimeout)\}", "45", text))
    states = asl["States"]
    for name in ("Daughter", "Neighbour", "Guard", "Everyone"):
        assert any(c["StringEquals"] == "ACCEPT" for c in states["After" + name]["Choices"])
    for state in states.values():
        if state["Type"] == "Task":
            assert "StateBusy" in state["Retry"][0]["ErrorEquals"]
        for c in state.get("Choices", []):
            assert c["Next"] in states
        if "Next" in state:
            assert state["Next"] in states


def test_lease_conflict_rejects_concurrent_ingestion(live):
    with store.elder_lock("papa-demo"):
        response = live[0].post("/sim/ping", json=ping(T))
    assert response.status_code == 409
    assert live[0].post("/sim/ping", json=ping(T)).status_code == 200


def test_home_between_consumed_and_next_token(live):
    inc = opened()
    rescue.resume("papa", inc, "ACCEPT")
    fence("ENTER", T + 1)
    assert geofence_event.confirm_home("papa", T + 61, True)
    escalation_notify.handler(
        {"elder_id": "papa", "incident_id": "inc-test", "stage": "DAUGHTER_ON_THE_WAY", "token": "next-token"}, None
    )
    assert json.loads(live[2].send_task_success.call_args.kwargs["output"]) == {"outcome": "HOME"}


def test_call_failure_keeps_workflow_waiting(live, monkeypatch):
    opened()

    def failed(*args):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(escalation_notify.voice, "call_papa", failed)
    escalation_notify.handler(
        {"elder_id": "papa", "incident_id": "inc-test", "stage": "ASK_PAPA", "token": "call-token"}, None
    )
    inc = store.get_active_incident("papa")
    assert inc["current_task_token"] == "call-token"
    assert any(entry["event"] == "DELIVERY_FAILED" for entry in inc["timeline"])
    live[2].send_task_success.assert_not_called()


def test_start_execution_has_deterministic_name(live, monkeypatch):
    monkeypatch.setenv("STATE_MACHINE_ARN", "arn:aws:states:ap-south-1:123456789012:stateMachine:raasta-escalation")
    store.create_incident("papa", "inc-test")
    live[2].start_execution.return_value = {"executionArn": "arn:execution:test"}
    event = {
        "detail-type": "Raasta.RiskAction",
        "detail": {"action": "ASK_PAPA", "elder_id": "papa", "incident_id": "inc-test"},
    }
    escalation_notify.handler(event, None)
    escalation_notify.handler(event, None)
    calls = live[2].start_execution.call_args_list
    assert calls[0].kwargs == calls[1].kwargs
    assert calls[0].kwargs["name"] == "inc-test"
    assert store.get_active_incident("papa")["execution_arn"] == "arn:execution:test"


def test_audit_admin_access_and_jwt_claims(live):
    from starlette.requests import Request

    request = Request(
        {
            "type": "http",
            "aws.event": {
                "requestContext": {
                    "authorizer": {
                        "jwt": {
                            "claims": {"sub": "subject", "username": "priya", "cognito:groups": "[family,familyadmin]"}
                        }
                    }
                }
            },
        }
    )
    principal = rescue.identity(request)
    assert principal.id == "priya" and "FamilyAdmin" in principal.roles
    assert live[0].get("/audit").status_code == 401


def test_delayed_fix_does_not_rewind_scheduled_budget(live):
    opened()
    sim.tick_silent("papa", T + 6 * 60)
    accounted = store.get_profile("papa")["budget_accounted_at"]
    sim.ingest("papa", sim.Ping(**ping(T + 5 * 60 + 30)))
    assert store.get_profile("papa")["budget_accounted_at"] == accounted
    budget = store.get_profile("papa")["risk_budget"]
    sim.tick_silent("papa", T + 6 * 60)
    assert store.get_profile("papa")["risk_budget"] == budget


def test_nudge_failure_does_not_prevent_escalation(live, monkeypatch, caplog):
    def failed(*args):
        raise RuntimeError("push unavailable")

    monkeypatch.setattr(sim.push, "wrist_nudge", failed)
    monkeypatch.setattr(sim, "geofence_membership", lambda *args: {"home": False, "corridor": False})
    live[0].post("/sim/ping", json=ping(T))
    result = live[0].post("/sim/ping", json=ping(T + 6 * 60))
    assert result.status_code == 200 and result.json()["risk_budget"] == 0
    incident = store.get_active_incident("papa-demo")
    assert incident and any(row["event"] == "DELIVERY_FAILED" for row in incident["timeline"])
    assert "continuing risk actions" in caplog.text
    details = [json.loads(c.kwargs["Entries"][0]["Detail"]) for c in live[3].put_events.call_args_list]
    assert [d["action"] for d in details] == ["NUDGE", "ASK_PAPA", "ESCALATE"]


def test_workflow_lease_collision_is_retryable(live):
    opened()
    event = {"elder_id": "papa", "incident_id": "inc-test", "stage": "ASK_PAPA", "token": "call-token"}
    with store.elder_lock("papa"), pytest.raises(escalation_notify.StateBusy):
        escalation_notify.handler(event, None)
    escalation_notify.handler(event, None)
    assert store.get_active_incident("papa")["current_task_token"] == "call-token"
