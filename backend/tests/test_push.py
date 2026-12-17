"""Web Push: real VAPID signing and encryption; only the HTTP POST to the push service is fake."""

import base64
import json
from unittest.mock import Mock

import boto3
import http_ece
import pytest
import pywebpush
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient
from moto import mock_aws

from raasta import authz, push, rescue, sim, store
from raasta.api import app

DEVICE = {"Authorization": "Basic " + base64.b64encode(b"papa:device-key").decode()}
AUTH = b"0123456789abcdef"


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


BROWSER = ec.generate_private_key(ec.SECP256R1())
P256DH = b64url(BROWSER.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint))


def subscription(name="phone", host="https://fcm.googleapis.com"):
    return {"endpoint": f"{host}/fcm/send/{name}", "expirationTime": None, "keys": {"p256dh": P256DH, "auth": b64url(AUTH)}}


@pytest.fixture
def posts(monkeypatch):
    """Stands in for Google's push service. Set posts.status[endpoint name] to make a device fail."""
    vapid_private = b64url(ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32, "big"))
    for k, v in {
        "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test", "AWS_DEFAULT_REGION": "ap-south-1",
        "USE_MOCKS": "false", "TABLE_NAME": "RaastaTable", "PUSH_FAKE": "false",
    }.items():
        monkeypatch.setenv(k, v)
    sent = Mock(calls=[], status={})

    def post(endpoint, data=None, headers=None, **kwargs):
        sent.calls.append((endpoint.rsplit("/", 1)[1], data, {k.lower(): v for k, v in headers.items()}))
        status = sent.status.get(endpoint.rsplit("/", 1)[1], 201)
        if isinstance(status, Exception):
            raise status
        return Mock(status_code=status, reason="", text=endpoint, headers={})

    monkeypatch.setattr(pywebpush.requests, "post", post)
    with mock_aws():
        store.table.cache_clear()
        sim.runtime_secret.cache_clear()
        boto3.client("dynamodb").create_table(
            TableName="RaastaTable", BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("PK", "SK")],
        )
        boto3.client("secretsmanager").create_secret(Name="raasta/runtime", SecretString=json.dumps(
            {"device_key": "device-key", "vapid_private": vapid_private, "vapid_subject": "mailto:team@example.com"}))
        yield sent
    store.table.cache_clear()
    sim.runtime_secret.cache_clear()


def decrypt(data):
    return json.loads(http_ece.decrypt(data, private_key=BROWSER, auth_secret=AUTH, version="aes128gcm"))


def test_papa_subscribes_and_the_nudge_arrives_readable(posts):
    api = TestClient(app)
    r = api.post("/push/subscribe", json={"subscription": subscription(), "who": "papa"}, headers=DEVICE)
    assert r.json() == {"ok": True}
    push.wrist_nudge("papa", "Papa, andhera ho gaya hai. घर चलिए।")
    [(_, data, headers)] = posts.calls
    assert decrypt(data) == {"kind": "wrist_nudge", "title": "Saathi",
                             "body": "Papa, andhera ho gaya hai. घर चलिए।", "url": "/saathi"}
    assert headers["urgency"] == "high" and headers["ttl"] == "600" and headers["authorization"].startswith("vapid ")


def test_same_device_twice_is_one_subscription(posts):
    for _ in range(2):
        push.subscribe("papa", "papa", push.check_subscription(subscription()))
    push.wrist_nudge("papa", "x")
    assert len(posts.calls) == 1


def test_family_identity_comes_from_the_login(posts, monkeypatch):
    api = TestClient(app)
    body = {"subscription": subscription("laptop"), "who": "papa"}
    assert api.post("/push/subscribe/family", json=body).status_code == 401
    monkeypatch.setattr(rescue, "identity", lambda r: authz.Principal("Responder", "priya", ("Family",)))
    assert api.post("/push/subscribe/family", json=body).json() == {"ok": True}
    assert [r["SK"].split("#")[1] for r in store.query_rows("papa", "PUSH#")] == ["priya"]
    for stranger in (authz.Principal("Responder", "x", ()), authz.Principal("Responder", "papa", ("Family",))):
        monkeypatch.setattr(rescue, "identity", lambda r, p=stranger: p)
        assert api.post("/push/subscribe/family", json=body).status_code == 403


def test_papas_route_needs_the_device_key_and_is_only_for_papa(posts):
    api = TestClient(app)
    assert api.post("/push/subscribe", json={"subscription": subscription()}).status_code == 401
    body = {"subscription": subscription(), "who": "priya"}
    assert api.post("/push/subscribe", json=body, headers=DEVICE).status_code == 403
    assert store.query_rows("papa", "PUSH#") == []


@pytest.mark.parametrize("bad", [
    {},
    subscription(host="http://fcm.googleapis.com"),
    subscription(host="https://169.254.169.254"),
    subscription(host="https://fcm.googleapis.com.evil.com"),
    subscription(host="https://fcm.googleapis.com@evil.com"),
    subscription(host="https://fcm.googleapis.com:8443"),
    subscription(host="https://evil.com/.push.apple.com"),
    {**subscription(), "keys": {"p256dh": "AAAA", "auth": b64url(AUTH)}},
    {**subscription(), "keys": "nope"},
])
def test_only_real_push_services_are_accepted(posts, bad):
    r = TestClient(app).post("/push/subscribe", json={"subscription": bad}, headers=DEVICE)
    assert r.status_code == 422


def test_alert_reaches_each_user_and_reports_who_was_missed(posts):
    push.subscribe("papa", "priya", subscription("priya"))
    push.subscribe("papa", "priyanka", subscription("priyanka"))
    with pytest.raises(push.PushError, match="rohit") as e:
        push.family_alert("papa", ["rohit", "priya"], "Papa needs help", "112", "/rescue?incident=i")
    assert "priya " not in str(e.value)
    [(device, data, _)] = posts.calls
    assert device == "priya" and decrypt(data)["url"] == "/rescue?incident=i"


def test_one_dead_device_does_not_stop_the_other_and_is_forgotten(posts):
    push.subscribe("papa", "priya", subscription("old"))
    push.subscribe("papa", "priya", subscription("new"))
    posts.status["old"] = 410
    push.family_alert("papa", ["priya"], "t", "b", "/rescue")
    assert [r["subscription"]["endpoint"].rsplit("/", 1)[1] for r in store.query_rows("papa", "PUSH#")] == ["new"]


@pytest.mark.parametrize("status", [500, 403, ConnectionError("https://fcm.googleapis.com/fcm/send/phone")])
def test_failure_is_raised_keeps_the_device_and_leaks_no_endpoint(posts, caplog, status):
    push.subscribe("papa", "papa", subscription())
    posts.status["phone"] = status
    with pytest.raises(push.PushError) as e:
        push.wrist_nudge("papa", "x")
    assert len(store.query_rows("papa", "PUSH#")) == 1
    assert "fcm/send" not in caplog.text + str(e.value)


def test_fake_mode_sends_nothing(posts, monkeypatch):
    monkeypatch.setenv("PUSH_FAKE", "true")
    push.wrist_nudge("papa", "x")
    push.family_alert("papa", ["priya"], "t", "b", "/")
    assert posts.calls == []
