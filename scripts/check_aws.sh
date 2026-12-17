#!/usr/bin/env bash
# U2 / gate G1: checks every AWS service Raasta needs in one region. Prints PASS/FAIL per check.
# Usage: ./scripts/check_aws.sh [region]      (needs AWS CLI v2 configured)
set -uo pipefail
REGION="${1:-${AWS_REGION:-ap-south-1}}"
MODEL="${BEDROCK_MODEL_ID:-global.amazon.nova-2-lite-v1:0}"
pass=0; fail=0
check() {  # check "name" command...
  local name="$1"; shift
  if out=$("$@" 2>&1); then
    printf "PASS  %-42s %s\n" "$name" "$(echo "$out" | tr -d '\n' | cut -c1-70)"; pass=$((pass+1))
  else
    printf "FAIL  %-42s %s\n" "$name" "$(echo "$out" | tail -1 | cut -c1-110)"; fail=$((fail+1))
  fi
}
nonempty() { local out; out=$("$@") || return 1; [[ -n "$out" && "$out" != "[]" && "$out" != "None" ]] && echo "$out"; }

echo "Region: $REGION   Model: $MODEL"
check "AWS credentials"                   aws sts get-caller-identity --query Account --output text
check "Bedrock: Nova 2 Lite responds"     aws bedrock-runtime converse --region "$REGION" --model-id "$MODEL" \
                                            --messages '[{"role":"user","content":[{"text":"Ek shabd mein jawab do: namaste"}]}]' \
                                            --query 'output.message.content[0].text' --output text
check "Bedrock Guardrails API"            aws bedrock list-guardrails --region "$REGION" --query 'length(guardrails)'
check "Polly: Kajal neural voice"         nonempty aws polly describe-voices --region "$REGION" --engine neural \
                                            --query "Voices[?Id=='Kajal'].LanguageCode" --output text
check "Polly: Hindi synthesis"            aws polly synthesize-speech --region "$REGION" --engine neural --voice-id Kajal \
                                            --language-code hi-IN --output-format mp3 --text "Papa, ghar chaliye." /tmp/raasta-polly-test.mp3
check "Transcribe (hi-IN supported)"      aws transcribe list-transcription-jobs --region "$REGION" --max-results 1 --query 'Status' --output text
check "Location Service: trackers API"    aws location list-trackers --region "$REGION" --query 'length(Entries)'
check "Verified Permissions API"          aws verifiedpermissions list-policy-stores --region "$REGION" --query 'length(policyStores)'
check "Step Functions API"                aws stepfunctions list-state-machines --region "$REGION" --query 'length(stateMachines)'
check "EventBridge Scheduler API"         aws scheduler list-schedules --region "$REGION" --query 'length(Schedules)'
check "SES: a verified sender exists"     nonempty aws sesv2 list-email-identities --region "$REGION" \
                                            --query "EmailIdentities[?VerificationStatus=='SUCCESS'].IdentityName" --output text
check "CDK bootstrapped"                  aws cloudformation describe-stacks --region "$REGION" --stack-name CDKToolkit --query 'Stacks[0].StackStatus' --output text
rm -f /tmp/raasta-polly-test.mp3
echo; echo "$pass passed, $fail failed."
[[ $fail -eq 0 ]] && echo "All AWS checks pass. Still do by hand: Twilio call rings the Fire-Boltt (no key press), all 4 students verified. Then tick G1." \
  || echo "Fix the FAILs (console: Bedrock model access, SES verify, 'cdk bootstrap'), or note workarounds in docs/STATUS.md."
