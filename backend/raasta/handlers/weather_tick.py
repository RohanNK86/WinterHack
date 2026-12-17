"""EventBridge Scheduler, every 5 min (owner: Chaithanya).

Open-Meteo (no key): hourly temperature_2m + visibility, daily sunset, for the elder's home lat/lon,
timezone Asia/Kolkata. Write PROFILE.weather. Also: 30 min before Papa's usual walk time, send the
pre-walk wrist nudge ("5:20 pe andhera ho jayega. Shawl pehen lijiye, 7° hai.") and, if
battery_pct < 30, "Phone charge kar lijiye".
"""


def handler(event, context):
    raise NotImplementedError("TODO(chaithanya)")
