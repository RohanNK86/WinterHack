"""C5: weather tick, pre-walk nudge, sundowning report, weekly email."""

import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import boto3
import httpx
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from raasta import authz, memory, push, rescue, sim, store, sundowning, weather
from raasta.api import app
from raasta.handlers import weather_tick, weekly_report

MOCK = json.loads((Path(__file__).parents[2] / "contracts/mocks/sundowning_report.json").read_text())


def ist(text):
    return datetime.fromisoformat(text).replace(tzinfo=memory.IST)


@pytest.fixture(autouse=True)
def table(monkeypatch):
    for k, v in {
        "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test", "AWS_DEFAULT_REGION": "ap-south-1",
        "AWS_REGION": "ap-south-1", "USE_MOCKS": "false", "AUTHZ_ENGINE": "local", "TABLE_NAME": "RaastaTable",
        "BEDROCK_MODEL_ID": "nova", "BEDROCK_GUARDRAIL_ID": "gr-1",
    }.items():
        monkeypatch.setenv(k, v)
    with mock_aws():
        store.table.cache_clear()
        sim.runtime_secret.cache_clear()
        boto3.client("dynamodb").create_table(
            TableName="RaastaTable", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("PK", "SK")],
        )
        boto3.client("secretsmanager").create_secret(
            Name="raasta/runtime", SecretString=json.dumps({"ses_from": "saathi@example.com"}))
        store.update_profile("papa", inside_home=True, home_lat=26.88123, home_lon=80.96789, usual_walk_min=35,
                             weather={"sunset_utc": "2026-12-17T17:21:00+05:30"})
        store.table().put_item(Item={"PK": "ELDER#papa", "SK": "RESP#01#priya", "name": "Priya", "role": "daughter"})
        yield
    store.table.cache_clear()
    sim.runtime_secret.cache_clear()


@pytest.fixture
def meteo(monkeypatch):
    """Open-Meteo, with the response shape copied from a real reply."""
    state = Mock(temp=7.0, sunset="2026-12-17T17:20", status=200, params=None)

    def get(url, params, timeout):
        state.params = params
        body = {
            "hourly": {"time": [f"2026-12-17T{h:02}:00" for h in range(24)],
                       "temperature_2m": [state.temp + (h != 16) for h in range(24)],
                       "visibility": [300.0 if h == 16 else 9000.0 for h in range(24)]},
            "daily": {"time": ["2026-12-17"], "sunset": [state.sunset]},
        }
        return httpx.Response(state.status, json=body, request=httpx.Request("GET", url))

    monkeypatch.setattr(weather.httpx, "get", get)
    return state


@pytest.fixture
def nudges(monkeypatch):
    sent = Mock()
    monkeypatch.setattr(push, "wrist_nudge", sent)
    return sent


# --- weather tick
def test_tick_stores_this_hours_weather_in_indian_time(meteo, nudges):
    weather_tick.tick("papa", ist("2026-12-17T16:30").astimezone(UTC))
    w = store.get_profile("papa")["weather"]
    assert (w["temp_c"], w["visibility_m"], w["sunset_utc"]) == (7, 300, "2026-12-17T17:20:00+05:30")
    nudges.assert_not_called()


def test_exact_home_is_not_sent_to_the_weather_service(meteo, nudges):
    weather_tick.tick("papa", ist("2026-12-17T12:00"))
    assert (meteo.params["latitude"], meteo.params["longitude"]) == (26.88, 80.97)


def test_weather_failure_is_raised_and_keeps_the_old_value(meteo, nudges):
    before = store.get_profile("papa")["weather"]
    meteo.status = 500
    with pytest.raises(httpx.HTTPStatusError):
        weather_tick.tick("papa", ist("2026-12-17T12:00"))
    assert store.get_profile("papa")["weather"] == before


def test_prewalk_nudge_goes_once_fifteen_minutes_before(meteo, nudges):
    store.update_profile("papa", battery_pct=20)
    for minute in (40, 45, 50, 55):
        weather_tick.tick("papa", ist(f"2026-12-17T16:{minute}"))
    nudges.assert_called_once_with(
        "papa", "Papa, 5:20 pe andhera ho jayega. Shawl pehen lijiye, 7° hai. Phone charge kar lijiye.")


def test_prewalk_nudge_retries_when_push_fails(meteo, nudges):
    nudges.side_effect = [push.PushError("x"), None]
    for minute in (45, 50, 55):
        weather_tick.tick("papa", ist(f"2026-12-17T16:{minute}"))
    assert nudges.call_count == 2


def test_no_nudge_when_already_out_or_nothing_to_say(meteo, nudges):
    store.update_profile("papa", inside_home=False)
    weather_tick.tick("papa", ist("2026-12-17T16:45"))
    store.update_profile("papa", inside_home=True, battery_pct=80)
    meteo.temp, meteo.sunset = 28.0, "2026-12-17T19:05"
    weather_tick.tick("papa", ist("2026-12-17T16:50"))
    nudges.assert_not_called()


def test_walk_time_is_configurable_and_dark_is_stated(meteo, nudges):
    store.update_profile("papa", usual_walk_start_local="18:00")
    weather_tick.tick("papa", ist("2026-12-17T17:50"))
    assert nudges.call_args.args[1].startswith("Papa, bahar andhera ho gaya hai.")


def test_no_profile_is_quiet(meteo, nudges):
    weather_tick.tick("nobody", ist("2026-12-17T16:45"))


# --- report
def ask(at, text="Priya kab aayegi?", topic="family_visit", sunset="17:21"):
    at = ist(at)
    h, m = map(int, sunset.split(":"))
    store.table().put_item(Item={
        "PK": "ELDER#papa", "SK": f"Q#{at.astimezone(UTC).isoformat(timespec='microseconds')}",
        "question_text": text, "topic": topic, "minutes_from_sunset": at.hour * 60 + at.minute - h * 60 - m})


def evening_week():
    for day in (14, 15, 16):
        for minute in (25, 35, 50):
            ask(f"2026-12-{day}T17:{minute}")
    ask("2026-12-15T16:00", "Chashma kahan hai?", "other")
    ask("2026-12-16T16:40", "TV ka remote?", "other")


def test_report_counts_and_shape_match_the_contract():
    evening_week()
    ask("2026-12-13T23:59")   # Sunday before
    ask("2026-12-21T00:00")   # Monday after
    r = sundowning.report("papa", date(2026, 12, 14))
    assert set(r) == set(MOCK)
    assert [b["bucket"] for b in r["by_minutes_from_sunset"]] == [b["bucket"] for b in MOCK["by_minutes_from_sunset"]]
    assert [b["count"] for b in r["by_minutes_from_sunset"]] == [1, 1, 9, 0]
    assert r["total_questions"] == 11
    assert r["top_questions"][0] == {"topic": "family_visit", "example": "Priya kab aayegi?", "count": 9}
    assert [q["count"] for q in r["top_questions"][1:]] == [1, 1]
    assert r["peak_window_local"] == "17:15-18:00"
    assert r["suggestions"] == [
        "Start the walk at 16:15 so he is home before sunset (17:21).",
        "Lights on at 17:10.",
        "A call from Priya around 17:30 may reduce repeat questions.",
    ]
    json.dumps(r)


def test_midnight_is_indian_midnight():
    ask("2026-12-14T00:10")   # still Sunday in UTC
    assert sundowning.report("papa", date(2026, 12, 14))["total_questions"] == 1


def test_no_suggestions_without_an_evening_pattern():
    for minute in range(10, 20):
        ask(f"2026-12-15T09:{minute}")
    assert sundowning.report("papa", date(2026, 12, 14))["suggestions"] == []


def test_empty_week():
    r = sundowning.report("papa", date(2026, 12, 14))
    assert (r["total_questions"], r["top_questions"], r["peak_window_local"], r["suggestions"]) == (0, [], None, [])


def test_report_route_is_family_only(monkeypatch):
    api = TestClient(app)
    assert api.get("/reports/sundowning").status_code == 401
    monkeypatch.setattr(rescue, "identity", lambda r: authz.Principal("Responder", "guard-1", ("Guard",)))
    assert api.get("/reports/sundowning").status_code == 403
    monkeypatch.setattr(rescue, "identity", lambda r: authz.Principal("Responder", "priya", ("Family",)))
    assert api.get("/reports/sundowning?week=2026-12-14").json()["week_start"] == "2026-12-14"
    default = date.fromisoformat(api.get("/reports/sundowning").json()["week_start"])
    assert default.weekday() == 0 and default <= datetime.now(memory.IST).date()
    assert api.get("/reports/sundowning?week=junk").status_code == 422


# --- weekly email
@pytest.fixture
def aws(monkeypatch):
    """Fake Bedrock and SES."""
    bedrock, ses = Mock(), Mock()
    real = boto3.client
    monkeypatch.setattr(boto3, "client", lambda name, *a, **k: {"bedrock-runtime": bedrock, "ses": ses}.get(name)
                        or real(name, *a, **k))
    return bedrock, ses


def says(text, stop="end_turn"):
    return {"stopReason": stop, "output": {"message": {"content": [{"text": text}]}}}


def body(ses):
    return ses.send_email.call_args.kwargs["Message"]["Body"]["Text"]["Data"]


GOOD = "He asked about Priya 9 times.\nMostly between 17:15 and 18:00.\nTry lights on at 17:10."


def test_email_has_checked_summary_and_code_numbers(aws):
    bedrock, ses = aws
    evening_week()
    bedrock.converse.return_value = says(GOOD)
    data = sundowning.report("papa", date(2026, 12, 14))
    weekly_report.send(data, weekly_report.summary(data))
    assert body(ses).startswith(GOOD)
    assert "Questions this week: 11" in body(ses) and "not a diagnosis" in body(ses)
    assert ses.send_email.call_args.kwargs["Destination"] == {"ToAddresses": ["saathi@example.com"]}


@pytest.mark.parametrize("reply", [
    says("He asked 400 times."), says("a\nb\nc\nd"), says(""), says("blocked", "guardrail_intervened"),
    RuntimeError("bedrock down"),
])
def test_bad_summary_is_left_out_and_the_email_says_so(aws, reply):
    bedrock, ses = aws
    evening_week()
    bedrock.converse.side_effect = [reply]
    data = sundowning.report("papa", date(2026, 12, 14))
    weekly_report.send(data, weekly_report.summary(data))
    assert body(ses).startswith(weekly_report.NO_SUMMARY) and "Questions this week: 11" in body(ses)


def test_weekly_handler_covers_the_last_seven_full_days(aws, monkeypatch):
    bedrock, _ = aws
    sent = []
    monkeypatch.setattr(weekly_report, "send", lambda data, text: sent.append(data))
    weekly_report.handler({}, None)
    expected = datetime.now(memory.IST).date() - timedelta(days=7)
    assert sent[0]["week_start"] == expected.isoformat()
    bedrock.converse.assert_not_called()   # nothing asked, nothing to summarise


def test_email_failure_is_raised(aws):
    aws[1].send_email.side_effect = RuntimeError("ses down")
    with pytest.raises(RuntimeError):
        weekly_report.handler({}, None)


def test_disclaimer_never_claims_a_diagnosis():
    assert re.search("not a diagnosis", sundowning.DISCLAIMER)
