#!/usr/bin/env bash
# U4: creates the demo Cognito users and groups mapping (see contracts/CONTRACT.md section 6).
# Passwords are generated and printed ONCE: paste them into team chat, never into git.
# Usage: ./scripts/create_users.sh <UserPoolId> [region]
set -euo pipefail
POOL="${1:?usage: create_users.sh <UserPoolId> [region]}"
REGION="${2:-${AWS_REGION:-ap-south-1}}"

# username|email|groups (space separated)
USERS=(
  "priya|priya@raasta.demo|family familyadmin"
  "rohit|rohit@raasta.demo|family"
  "sharma-ji|sharmaji@raasta.demo|neighbour"
  "guard-1|guard1@raasta.demo|guard"
)

printf "%-10s %-22s %s\n" USER PASSWORD GROUPS
for row in "${USERS[@]}"; do
  IFS='|' read -r user email groups <<<"$row"
  pw="Raasta-$(openssl rand -hex 4)-$(openssl rand -hex 2 | tr 'a-f' 'A-F')!"
  if ! aws cognito-idp admin-get-user --region "$REGION" --user-pool-id "$POOL" --username "$user" >/dev/null 2>&1; then
    aws cognito-idp admin-create-user --region "$REGION" --user-pool-id "$POOL" --username "$user" \
      --user-attributes Name=email,Value="$email" Name=email_verified,Value=true \
      --message-action SUPPRESS >/dev/null
  fi
  aws cognito-idp admin-set-user-password --region "$REGION" --user-pool-id "$POOL" --username "$user" \
    --password "$pw" --permanent
  for g in $groups; do
    aws cognito-idp admin-add-user-to-group --region "$REGION" --user-pool-id "$POOL" --username "$user" --group-name "$g"
  done
  printf "%-10s %-22s %s\n" "$user" "$pw" "$groups"
done
echo; echo "Re-running resets the passwords. Post these in team chat only."
