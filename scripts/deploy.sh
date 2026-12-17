#!/usr/bin/env bash
# U4 / gates G2, G9: build the Lambda bundle, deploy the CDK stack, print the values for docs/STATUS.md.
# Usage:
#   ./scripts/deploy.sh                       # first deploy: mock API (web can start at once)
#   ./scripts/deploy.sh --live                # real backend (after G4)
#   ./scripts/deploy.sh --live --web https://main.xxxx.amplifyapp.com   # after Amplify (G9)
#   ./scripts/deploy.sh --live -c voiceFake=false -c pushFake=false      # real calls/push (after G5)
#   extra flags go straight to cdk, e.g. -c bedrockModelId=... -c budgetEmail=you@x.com
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REGION="${AWS_REGION:-ap-south-1}"
MOCKS=true; WEB=""; EXTRA=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --live) MOCKS=false; shift ;;
    --web) WEB="$2"; shift 2 ;;
    *) EXTRA+=("$1"); shift ;;
  esac
done

echo "== tests"
(cd "$ROOT/backend" && python3 -m pytest -q)

echo "== build lambda bundle"
"$ROOT/scripts/build_lambda.sh"

echo "== cdk deploy (region $REGION, useMocks=$MOCKS)"
cd "$ROOT/infra"
[[ -d .venv ]] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
source .venv/bin/activate
ARGS=(-c "region=$REGION" -c "useMocks=$MOCKS")
[[ -n "$WEB" ]] && ARGS+=(-c "webOrigin=$WEB")
CDK=(cdk); command -v cdk >/dev/null || CDK=(npx -y aws-cdk@2)
"${CDK[@]}" deploy Raasta --require-approval never --outputs-file "$ROOT/infra/outputs.json" "${ARGS[@]}" ${EXTRA[@]+"${EXTRA[@]}"}

echo "== values for docs/STATUS.md"
python3 - "$ROOT/infra/outputs.json" <<'PY'
import json, sys
o = json.load(open(sys.argv[1]))["Raasta"]
for k in ["ApiUrl","UserPoolId","UserPoolClientId","AudioBucket","StateMachineArn","PolicyStoreId","GuardrailId","TrackerName","EventBus"]:
    print(f"{k}={o.get(k,'')}")
PY
echo "MapsApiKey=$(aws location describe-key --region "$REGION" --key-name raasta-web-maps --query Key --output text 2>/dev/null || echo '?')"
API=$(python3 -c "import json;print(json.load(open('$ROOT/infra/outputs.json'))['Raasta']['ApiUrl'])")
echo; echo "== smoke test: $API/health"
curl -fsS "$API/health" && echo
echo; echo "Paste the block above into docs/STATUS.md (Deployed values), commit, push, and tick the gate."
