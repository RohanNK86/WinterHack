# Deploy Raasta from VS Code PowerShell

Run these commands in the Windows PowerShell terminal in this repository. No CloudShell, Bash, WSL, Docker, or global CDK installation is required. The native helper is `scripts/aws_windows.ps1`.

The helper's `Prepare` action builds and synthesizes locally. `Deploy` creates/updates AWS resources. `Secret` and `Users` change the deployed account. Its first deployment defaults to mock API responses and fake voice/push.

**Current account constraint: remain on the Free account plan.** Pass `-FreePlan` on every Prepare/Deploy command below. This runs the bundled Cedar policy engine inside Lambda (`AUTHZ_ENGINE=local`) and omits Amazon Verified Permissions, which this account cannot access. The Cedar policy files, privacy rules, authorization audits and GPS closure rules remain enforced. This mode does not upgrade the account or turn off authorization. AWS usage still consumes applicable credits; Bedrock availability depends on account verification. Twilio is a separate provider and real calling is not guaranteed to be free.

## 1. Use the AWS account holding your credits

In AWS Console, check Billing -> Credits: active credit, expiry, balance, eligible services, and account ID. Enable root MFA and use an authorized administrator identity for this hackathon deployment. The existing local `Khaos` identity was denied `cloudformation:DescribeStacks`; logging in successfully does not establish deployment permission.

Choose Mumbai (`ap-south-1`). Set up your budget email alert. An alert does not cap spending. AWS credits do not pay Twilio charges.

AWS CLI, Node, npm and uv were already installed on this machine when this guide was prepared. The helper uses `npx.cmd` to avoid the blocked `npm.ps1`/`npx.ps1` launchers.

## 2. Start PowerShell and sign in

```powershell
Set-Location 'D:\KhaOS\WinterHack\WinterHack'
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

$env:AWS_PROFILE = 'raasta-admin'
$env:AWS_REGION = 'ap-south-1'
$env:AWS_DEFAULT_REGION = 'ap-south-1'
$env:AWS_PAGER = ''

aws login --profile raasta-admin
aws sts get-caller-identity --profile raasta-admin
aws cloudformation list-stacks --profile raasta-admin --region ap-south-1 --max-items 1
```

Use the browser to sign in as the authorized identity in the credited account. Select Mumbai if prompted. Stop on `AccessDenied`; this requires correcting the identity/permissions, not changing the build commands.

The installed CLI supports `aws login`. An administrator identity needs the `SignInLocalDevelopmentAccess` permission for this login method. If your organization instead uses IAM Identity Center, configure its SSO profile and use that profile name in every command below. Do not create root access keys.

## 3. Check the model and email services

In Mumbai, open Bedrock's model catalog/playground and test Nova 2 Lite. The current model ID is `global.amazon.nova-2-lite-v1:0`; verify that this profile can actually be invoked from your account.

Open SES -> Identities, verify the team sender email, and click its inbox verification link. In the SES sandbox, report recipients must be verified too. Initially the report can go to the same verified sender address.

Real calls can wait while `VoiceFake=true`. Later, configure Twilio's account, supported outgoing number and India voice geographic permissions. Save the SID and token privately. A Twilio outgoing `+91` caller ID is not supported for these calls; Papa's `+91` number is the destination.

## 4. Deploy the backend infrastructure

Replace the email below with your own alert email:

```powershell
.\scripts\aws_windows.ps1 -Action Deploy -AwsProfile raasta-admin -FreePlan -Bootstrap -BudgetEmail 'YOUR_EMAIL'
```

This installs the Python 3.12 environment at `infra/.venv`, runs backend tests, builds the Linux ARM64 Lambda dependencies, copies current code/policies/mocks, bootstraps CDK, deploys the `Raasta` stack, prints outputs, and requests `/health`.

Read and approve CDK's permission-change prompt when it appears. For later updates, omit `-Bootstrap` and keep the same `-BudgetEmail` to retain the stack-managed budget.

Without `-FreePlan`, the Deploy action checks managed Verified Permissions access and stops if it is blocked. Use `-FreePlan` for this account. The helper never upgrades the account automatically. In this mode the outputs include `AuthzEngine=local` and omit `PolicyStoreId`.

If a failed first deployment leaves `Raasta` in `ROLLBACK_COMPLETE`, fix the underlying errors first. Then review the failed stack's resources and delete that failed `Raasta` stack in CloudFormation before retrying. Keep the successful `CDKToolkit` bootstrap stack.

To prepare locally without deploying AWS resources:

```powershell
.\scripts\aws_windows.ps1 -Action Prepare -AwsProfile raasta-admin -FreePlan
```

The helper uses normal CDK asset staging and passes the explicit virtual-environment interpreter. Staging must stay enabled: some generated custom-resource assets are temporary until CDK copies them into its output directory. Do not copy your Windows Python packages into Lambda: the helper separately resolves Linux ARM64 wheels.

A successful first mock deployment provides an API URL, not a hosted frontend or proof that the real providers work. Save the outputs in `docs/STATUS.md` through a PR.

## 5. Configure runtime secrets and demo logins

```powershell
.\scripts\aws_windows.ps1 -Action Secret -AwsProfile raasta-admin
.\scripts\aws_windows.ps1 -Action Users -AwsProfile raasta-admin
```

`Secret` prompts for Twilio values and the SES sender, generates missing device/VAPID keys, and updates `raasta/runtime`. Blank Twilio fields are allowed while voice stays fake. It preserves existing keys and optional fields. Its temporary JSON file is outside the repository and deleted after use. Retrieve `device_key` privately in Secrets Manager for OwnTracks.

`Users` creates priya, rohit, sharma-ji and guard-1, assigns groups, prints new passwords once, and prints Cognito sub values. It preserves passwords of existing users. If these users were previously created, use the team's existing passwords.

Keep tokens, passwords, device keys, phone numbers and the private seed file out of commits and screenshots. The VAPID public key is safe for frontend configuration.

G2 is complete when the mock deployment, runtime configuration and Cognito users are verified. G1 separately requires the service/account checks, actual watch-call evidence and student verifications in the team plan.

## 6. Seed profiles, geofences and responders

```powershell
$raastaPrivate = Join-Path $env:LOCALAPPDATA 'Raasta'
New-Item -ItemType Directory -Path $raastaPrivate -Force | Out-Null
$raastaSeed = Join-Path $raastaPrivate 'seed.json'
notepad.exe $raastaSeed
```

Paste the private JSON template from `backend/ROHAN_HANDOFF.md`, section R4. Replace every placeholder before running it:

- Both `papa` and `papa-demo` need measured loops of at least three `[longitude, latitude]` numeric points. Their first point is home.
- Provide priya, sharma-ji and guard-1 with real phone numbers, roles and the Cognito subs printed in step 5.
- Save the file outside the repository, at the path opened above.

```powershell
$env:TABLE_NAME = 'RaastaTable'
$env:GEOFENCE_COLLECTION = 'raasta-geofences'

& .\infra\.venv\Scripts\python.exe -X utf8 scripts/seed_demo.py --config $raastaSeed --dry-run
```

Proceed only when the dry run succeeds:

```powershell
& .\infra\.venv\Scripts\python.exe -X utf8 scripts/seed_demo.py --config $raastaSeed
```

Check the four home/corridor geofences and the DynamoDB profiles/responders/memory facts before ticking G3. Rerunning seeding preserves existing rows; it does not update existing contact/profile fields.

The current seed script does not populate Papa's own phone number. Add it privately after seeding:

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'backend'
& .\infra\.venv\Scripts\python.exe -X utf8 -c "from getpass import getpass; from raasta import store; store.update_profile('papa', phone_e164=getpass('Papa phone in +91 format: ')); print('Papa phone saved.')"
```

## 7. Switch the API to real data

```powershell
.\scripts\aws_windows.ps1 -Action Deploy -AwsProfile raasta-admin -FreePlan -UseMocks false -BudgetEmail 'YOUR_EMAIL'
```

Voice and push remain fake. Test OwnTracks, `/sim/ping`, `/sim/status`, risk actions, Step Functions, Cedar privacy, audit rows and the 60-second home debounce. OwnTracks uses `<ApiUrl>/gps/ping` and Basic authentication `papa:<device_key>`.

Only mark G4 after real pings and the deployed behavior pass. Changing a local environment variable does not change an existing Lambda: redeploy with the parameters above.

## 8. Enable real voice and push for controlled tests

After credentials, Papa's phone, Twilio calling permission and browser subscriptions are ready:

```powershell
.\scripts\aws_windows.ps1 -Action Deploy -AwsProfile raasta-admin -FreePlan -UseMocks false -VoiceFake false -PushFake false -BudgetEmail 'YOUR_EMAIL'
```

You can enable one provider at a time. Push needs an actual PWA/service worker and subscriptions; that frontend is still separate work. Test the watch ringing, Hindi conversation, responder acceptance, notifications, proximity checks and GPS closure before ticking G5/G6/G7.

The public simulator's `papa-demo` does not place real calls unless the secret contains `demo_calls: true`. Keep that off for public use; enable it only for team-controlled call tests, preserving the other secret fields.

## 9. Host the web app later

Wait for Sinchana's actual `web/package.json`, app and successful build. The current placeholder web job can be green without building an app.

Create an Amplify app connected to this repository/main, with monorepo app root `web`. Configure the exact environment names from the frontend. Planned names are NEXT_PUBLIC_API_URL, NEXT_PUBLIC_USER_POOL_ID, NEXT_PUBLIC_USER_POOL_CLIENT_ID, NEXT_PUBLIC_REGION, NEXT_PUBLIC_MAPS_API_KEY, NEXT_PUBLIC_VAPID_PUBLIC_KEY, and NEXT_PUBLIC_USE_MOCKS=false.

Retrieve the Maps key with `aws location describe-key --key-name raasta-web-maps --profile raasta-admin --region ap-south-1 --query Key --output text`. The public VAPID key is printed by the Secret action. Do not dump the whole runtime secret into terminal logs.

Once Amplify provides its URL, redeploy with all the live settings you intend to retain:

```powershell
.\scripts\aws_windows.ps1 -Action Deploy -AwsProfile raasta-admin -FreePlan -UseMocks false -VoiceFake false -PushFake false -WebOrigin 'https://YOUR_APP.amplifyapp.com' -BudgetEmail 'YOUR_EMAIL'
```

Test from a fresh browser and record G8/G9 only when the real app and zero-login simulator work.

## 10. Measurement and later automatic deployment

After a complete live walk, run `scripts/measure_latency.py` with `infra/.venv/Scripts/python.exe`, your API URL and papa-demo's home latitude/longitude. The two GPS/home latency emitters still need implementing; the report cannot manufacture missing samples. Commit the resulting report through a PR, and collect the CloudWatch dashboard, X-Ray and Step Functions screenshots plus real walk video for G10.

GitHub OIDC is optional for these local deploys. To enable automatic deployment later, configure the IAM GitHub provider/role and repository variables from `TEAM_PLAN.md`, and set `AUTHZ_ENGINE=local` for this Free-plan account. `DEPLOY_ENABLED=false` only pauses GitHub deploys; it does not disable these local commands or stop running AWS resources.

Protect main with required PR/CI checks. Account IDs, output resource IDs and API URLs are configuration; credentials and private seed contacts stay private. Do not tick live gates from local tests alone.

After judging, explicitly remove unneeded AWS resources and the Twilio number. Do not delete the stack before judges finish using the URL.

References: [AWS local browser login](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html), [CDK CLI options](https://docs.aws.amazon.com/cdk/v2/guide/cli.html), [credits](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/useconsolidatedbilling-credits.html), [SES sandbox](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html).
