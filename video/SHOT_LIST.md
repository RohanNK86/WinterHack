# Shot list (Saturday dusk shoot, G10)

Sunset in Bengaluru mid-December is about 5:55 PM; in Lucknow (the story's setting) about 5:20 PM. Start setting up at **5:15 PM**,
walk at **5:35 PM**, so the "lost" part is filmed in the last light. Roles from TEAM_PLAN §3: Rohan walks (Papa), Chaithanya films
watch close-ups, Sinchana is the main camera, Subhash records screens and latency.

| # | Shot | Who / device | Length | Notes |
|---|---|---|---|---|
| S1 | Papa leaves the gate (campus "home"), wide, dusk | Sinchana, phone camera 1080p/30, landscape | 6 s | Shawl, slow walk. Gate = first point of `phone/campus_loop.json` |
| S2 | Street light turning on / fog (haze) | Sinchana | 3 s | B-roll; any light post |
| S3 | Phone into pocket, watch on wrist | Chaithanya, close-up | 4 s | Watch screen visible |
| S4 | Screen: `/` → Walk Papa → Normal | Subhash, screen recording (OBS) | 12 s | Live URL, fresh browser |
| S5 | Walker turns off the usual loop | Sinchana | 6 s | Follow from behind |
| S6 | Screen: Lost at dusk, budget draining | Subhash | 10 s | Or the real walk on `/rescue` |
| S7 | Watch buzz: wrist nudge text | Chaithanya | 4 s | Macro, steady hand |
| S8 | Watch rings; "Haan, theek hoon" on the wrist | Chaithanya | 6 s | Clear audio: clip-on mic if possible |
| S9 | Step Functions console graph advancing | Subhash | 8 s | AWS console, zoom 125 % |
| S10 | Priya's `/rescue`: private → map unlocks | Sinchana's phone, screen record | 10 s | Log in as `priya` beforehand |
| S11 | Responder arrives, taps "I'm with Papa" | Sinchana | 6 s | Responder must be ≤ 50 m |
| S12 | Walk back in through gate; timeline "Closed: home" | Sinchana + screen | 8 s | Wait ≥ 60 s inside home for the debounce |
| S13 | `/saathi`: "Priya kab aayegi?" + spoken answer | Papa's phone, screen record with audio | 10 s | Install the PWA first |
| S14 | `/home` Memory Book | Subhash | 5 s | |
| S15 | `/doctor` chart | Subhash | 7 s | |
| S16 | `docs/architecture.png` slow zoom | edit | 12 s | Ken Burns in the editor |
| S17 | Terminal `pytest -q` green | Subhash | 5 s | Large font |
| S18 | `docs/measured-latency.md` | Subhash | 6 s | After G10 numbers exist |
| S19 | Live URL, Walk Papa, `/audit`, 112 banner | Subhash | 12 s | |

## Checklist before 5:15 PM
- [ ] OwnTracks on the walker's phone passes the pocket test (`phone/OWNTRACKS.md` §5)
- [ ] Saathi PWA installed, consent saved, wrist nudges on, watch paired for calls
- [ ] Priya, Sharma-ji logged in on their phones, alerts turned on (`/home` → Turn on alerts)
- [ ] Deploy freeze on (`DEPLOY_ENABLED=false`)
- [ ] Phones charged > 70 %, Do Not Disturb **off** on the watch phone, ringer up
- [ ] Spare battery / power bank
