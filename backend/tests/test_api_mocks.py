"""The mock API serves every contract route, so the web can be built before the backend."""

import os

os.environ["USE_MOCKS"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from raasta.api import app  # noqa: E402

client = TestClient(app)


def test_health():
    assert client.get("/health").json()["ok"] is True


def test_status_and_location_gating_in_mocks():
    assert client.get("/elder/status").json()["state"] == "HOME"
    assert client.get("/elder/status?state=alert").json()["incident"]["status"] == "ACTIVE_OUTSIDE_HOME"
    assert client.get("/elder/location").status_code == 403
    assert "lat" in client.get("/elder/location?state=alert").json()


def test_ownTracks_gets_an_array():
    assert client.post("/gps/ping", json={"_type": "location", "lat": 1, "lon": 2, "tst": 3}).json() == []


def test_other_routes():
    assert client.post("/saathi/ask", json={"text": "Priya kab aayegi?"}).json()["grounded"] is True
    assert len(client.get("/memory").json()["items"]) == 3
    assert client.get("/reports/sundowning").json()["peak_window_local"]
