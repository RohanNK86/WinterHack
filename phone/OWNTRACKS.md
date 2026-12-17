# Papa's phone: OwnTracks setup (task S5)

A web page cannot send GPS while the screen is locked, so Papa's Android phone runs **OwnTracks**
(open source, free, Play Store) in HTTP mode. It posts his position to Raasta every ~15 s while he
walks, from his pocket, screen locked. The Saathi PWA (`/saathi`) is only for questions, the
"call me" button and wrist nudges. It does no tracking.

Time needed: about 15 minutes per phone, plus a 10-minute pocket test.

---

## 0. What you need

| Thing | Where it comes from |
|---|---|
| `ApiUrl` | `docs/STATUS.md` → "Deployed values" (gate **G2**) |
| Device key | `device_key` in the `raasta/runtime` secret. Ask Subhash, **team chat only**. Never put it in git or in a screenshot. |
| Android phone, Android 10 or newer | Papa's phone (for the demo: the walker's phone) |

## 1. Install

1. Play Store → **OwnTracks** (publisher: OwnTracks) → Install.
2. Open it. Allow **Location → "Allow all the time"**. Android asks in two steps: first "While using the app", then
   *Settings → Location permission → Allow all the time*. Without "all the time" it stops when the screen locks.
3. Allow **notifications** (OwnTracks shows a small permanent notification. That is what keeps it alive).

## 2. Connection (Preferences → Connection)

| Setting | Value |
|---|---|
| Mode | **HTTP** |
| Host / URL | `<ApiUrl>/gps/ping`, e.g. `https://abc123.execute-api.ap-south-1.amazonaws.com/gps/ping` |
| Identification → Username | `papa` |
| Identification → Password | the device key |
| Identification → Device ID | `pp` |
| Identification → Tracker ID | `pp` |
| Security → TLS | on (the URL is https) |

Raasta answers `[]` to every OwnTracks post, which is what OwnTracks expects. A wrong password gives
`401` (the OwnTracks status screen shows the last error).

**Shortcut:** instead of typing, copy [`owntracks.otrc.example`](owntracks.otrc.example) to a file
named `raasta.otrc`, fill in the URL and password **on the phone only**, open it with OwnTracks
(Preferences → Configuration management → Import), then delete the file.

## 3. Tracking mode and interval

1. On the map screen tap the **mode** button (top bar) until it says **Move**. Move mode reports
   continuously while he walks. ("Significant" mode only reports every few hundred metres: too slow.)
2. Preferences → Advanced:
   - **Move mode locator interval**: `15` seconds
   - **Locator displacement**: `0` m
   - **Locator priority**: high accuracy
   - **Extended data**: on (sends battery %, used for the low-battery nudge)

## 4. Stop Android killing it (the step everyone forgets)

- Settings → Apps → OwnTracks → **Battery → Unrestricted** (older phones: "Don't optimise").
- Settings → Apps → OwnTracks → **Mobile data → Background data: on**, and turn off Data Saver for it.
- Xiaomi / Redmi / POCO: Security app → Autostart → OwnTracks **on**; Battery saver → OwnTracks → **No restrictions**.
- Samsung: Battery → Background usage limits → remove OwnTracks from "Sleeping apps"; add it to "Never sleeping apps".
- Vivo / Oppo / Realme: Battery → High background power consumption → allow OwnTracks.
- Recent-apps screen: lock (pin) the OwnTracks card so "clear all" does not close it.

## 5. The 10-minute pocket test (must pass before the dusk shoot)

1. Note the time. Lock the screen. Put the phone in a trouser pocket.
2. Walk for 10 minutes (part of the campus loop is fine).
3. Check that the pings arrived, one of:
   - CloudWatch Logs for the API Lambda: a `/gps/ping` line about every 15 s;
   - or the family web `/home`: "His phone … seen just now" and battery % updating.
4. **Pass** = no gap longer than 60 s. A gap longer than 5 minutes counts as "signal lost" and drains the
   risk budget, so a phone that sleeps in the pocket would raise false alarms.

| Date | Phone model | Android | Interval seen | Longest gap | Pass? |
|---|---|---|---|---|---|
| | | | | | |

If it fails: re-check step 4 (battery), then make sure Move mode is still selected after locking.

## 6. Measure the campus loop (for Rohan's seed, R4)

The demo elder `papa-demo` walks a loop around our campus (MSRIT, Bengaluru). The geofences
(`home` = 60 m round the first point, `corridor` = 40 m either side of the loop) are built from
these points by `scripts/seed_demo.py`, and the two "Walk Papa" scenarios are generated from the
**same** points, so measure once and use it in both places.

1. On the phone, open `<web URL>/measure/` (no login; nothing leaves the phone).
2. Stand at "home" (the start of the loop) and tap **Start**. Walk the usual loop with the screen on. It
   keeps a point every ~25 m.
3. Back at the start, tap **Stop**, then **Copy JSON**.
4. Paste it into [`campus_loop.json`](campus_loop.json) (replace `loop`, set `"measured": true`), then:
   ```bash
   cd web && npm run walks     # regenerates public/walks/normal.json and lost-at-dusk.json
   ```
5. Send the same `loop` array to Rohan for the seed config (`elders.papa-demo.loop`) and to Subhash to
   run the seed (gate **G3**). Until then `campus_loop.json` holds an **approximate** loop drawn from
   the map (`"measured": false`).

## Privacy notes (Papa agreed to these at setup, see `/saathi` consent screen)

- Nobody can see where he is while he is at home (Cedar policy `no-location-at-home`).
- During an alert only people the ladder has reached see the map (`responder-live-location`).
- Raw pings are deleted after 7 days (DynamoDB TTL).
- If he leaves the phone at home, Raasta thinks he is home. Say so to the family.
