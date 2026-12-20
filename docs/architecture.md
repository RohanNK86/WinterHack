# Architecture diagram

![Raasta architecture](architecture.png)

- **Source:** [`architecture.svg`](architecture.svg), hand-written SVG. Edit the text or boxes in any editor.
- **Render the PNG** (1600×980, for the README and the video), from the repo root:
  ```bash
  # Windows (Edge or Chrome both work)
  "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new --disable-gpu --hide-scrollbars \
    --window-size=1600,980 --screenshot="$PWD/docs/architecture.png" "file:///$PWD/docs/architecture.svg"
  # macOS / Linux
  google-chrome --headless=new --hide-scrollbars --window-size=1600,980 \
    --screenshot="$PWD/docs/architecture.png" "file://$PWD/docs/architecture.svg"
  ```

How to read it (the same story as the video, 2:10–2:40):

1. **Papa** carries a phone running OwnTracks (GPS every 15 s, screen locked) and a ₹1,500 Bluetooth-calling watch.
2. Each ping goes through **API Gateway → Lambda**, which updates his position in **Amazon Location**. The **Winter Risk Budget** is
   plain code: it drains only when he is off route, overdue or silent, faster at dusk, in cold or in fog.
3. At budget 20 the Lambda puts `ASK_PAPA` on **EventBridge**, which starts the **Step Functions** ladder: Papa's watch, then
   Priya, Sharma-ji, the guard, everyone. Calls go out through **Twilio**, alerts through **Web Push**.
4. Every location read, close, page and Saathi tool call is decided by **Cedar policies inside Lambda** and written to the
   audit table. Nobody sees him at home; each responder sees the map only once the ladder reaches them.
5. Only a **GPS-confirmed home ENTER** (two fixes 60 s apart) ends the ladder. "Haan, theek hoon" on a call is logged, never trusted.
6. **Saathi** (Strands agent using Claude, checked by a Bedrock Guardrail) answers his repeated questions only from the family's
   Memory Book, in Hindi (Transcribe in, Polly Kajal out). The questions, timed against sunset, become the weekly doctor report.
