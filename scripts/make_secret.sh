#!/usr/bin/env bash
# U3: fills Secrets Manager `raasta/runtime`. Generates device/sim keys and VAPID keys, asks for Twilio + SES values.
# Nothing is written to the repo; the temp file is deleted. Run AFTER the first `cdk deploy` (the secret is created by CDK).
# Usage: ./scripts/make_secret.sh [region]
set -euo pipefail
REGION="${1:-${AWS_REGION:-ap-south-1}}"
TMP="$(mktemp -t raasta-secret)"; trap 'rm -f "$TMP"' EXIT

read -rp  "Twilio Account SID: " TW_SID
read -rsp "Twilio Auth Token (hidden): " TW_TOKEN; echo
read -rp  "Twilio phone number (E.164, e.g. +14155550123): " TW_FROM
read -rp  "SES verified sender email: " SES_FROM
read -rp  "Team contact email (for VAPID subject): " CONTACT

echo "Generating VAPID keys..."
VAPID_JSON="$(npx --yes web-push generate-vapid-keys --json)"
DEVICE_KEY="$(openssl rand -hex 16)"
SIM_KEY="$(openssl rand -hex 16)"

TW_SID="$TW_SID" TW_TOKEN="$TW_TOKEN" TW_FROM="$TW_FROM" SES_FROM="$SES_FROM" CONTACT="$CONTACT" \
DEVICE_KEY="$DEVICE_KEY" SIM_KEY="$SIM_KEY" VAPID_JSON="$VAPID_JSON" python3 - "$TMP" <<'PY'
import json, os, sys
e = os.environ
v = json.loads(e["VAPID_JSON"])
json.dump({
  "twilio_account_sid": e["TW_SID"], "twilio_auth_token": e["TW_TOKEN"], "twilio_from_number": e["TW_FROM"],
  "device_key": e["DEVICE_KEY"], "sim_key": e["SIM_KEY"],
  "vapid_public": v["publicKey"], "vapid_private": v["privateKey"], "vapid_subject": "mailto:" + e["CONTACT"],
  "ses_from": e["SES_FROM"],
}, open(sys.argv[1], "w"))
PY

aws secretsmanager put-secret-value --region "$REGION" --secret-id raasta/runtime --secret-string "file://$TMP" >/dev/null
echo "Secret raasta/runtime updated."
echo
echo "Share in team chat (not in git):"
echo "  OwnTracks: user 'papa', password = device_key  -> Sinchana (task S5)"
echo "  Device key: $DEVICE_KEY"
echo "  VAPID public key (web needs it as NEXT_PUBLIC_VAPID_PUBLIC_KEY): $(VAPID_JSON="$VAPID_JSON" python3 -c 'import json,os;print(json.loads(os.environ["VAPID_JSON"])["publicKey"])')"
