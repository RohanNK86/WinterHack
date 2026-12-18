"""Weather and sunset from Open-Meteo (no key), and the pre-walk nudge text. Owner: Chaithanya."""

from __future__ import annotations

from datetime import datetime

import httpx

from raasta.memory import IST

URL = "https://api.open-meteo.com/v1/forecast"
COLD_C = 15
LOW_BATTERY_PCT = 30


def fetch(lat: float, lon: float, now: datetime) -> dict:
    """PROFILE.weather for this hour. Raises on any failure, so old weather is never passed off as new."""
    params = {
        "latitude": round(float(lat), 2),   # about 1 km: enough for weather, and does not reveal the house
        "longitude": round(float(lon), 2),
        "hourly": "temperature_2m,visibility",
        "daily": "sunset",
        "timezone": "Asia/Kolkata",
        "forecast_days": 1,
    }
    response = httpx.get(URL, params=params, timeout=8)
    response.raise_for_status()
    data = response.json()
    hour = data["hourly"]["time"].index(now.astimezone(IST).strftime("%Y-%m-%dT%H:00"))
    return {
        "temp_c": float(data["hourly"]["temperature_2m"][hour]),
        "visibility_m": float(data["hourly"]["visibility"][hour]),
        "sunset_utc": datetime.fromisoformat(data["daily"]["sunset"][0]).replace(tzinfo=IST).isoformat(),
        "updated_at": now.isoformat(timespec="seconds"),
    }


def _clock(at: datetime) -> str:
    return f"{at.hour % 12 or 12}:{at:%M}"


def prewalk_text(weather: dict, battery_pct: int | None, walk_start: datetime, walk_min: float) -> str | None:
    """One short line for the watch, or None when there is nothing worth buzzing him for."""
    sunset = datetime.fromisoformat(weather["sunset_utc"]).astimezone(IST)
    parts = []
    if sunset <= walk_start:
        parts.append("bahar andhera ho gaya hai.")
    elif (sunset - walk_start).total_seconds() / 60 <= walk_min:
        parts.append(f"{_clock(sunset)} pe andhera ho jayega.")
    if weather["temp_c"] <= COLD_C:
        parts.append(f"Shawl pehen lijiye, {round(weather['temp_c'])}° hai.")
    if battery_pct is not None and battery_pct < LOW_BATTERY_PCT:
        parts.append("Phone charge kar lijiye.")
    return "Papa, " + " ".join(parts) if parts else None
