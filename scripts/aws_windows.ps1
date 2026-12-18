# Native Windows setup. Prepare only builds/synthesizes locally; Deploy changes AWS.
[CmdletBinding()]
param(
    [ValidateSet('Prepare', 'Deploy', 'Secret', 'Users')]
    [string]$Action = 'Prepare',
    [string]$AwsProfile = 'default',
    [string]$Region = 'ap-south-1',
    [ValidateSet('true', 'false')][string]$UseMocks = 'true',
    [ValidateSet('true', 'false')][string]$VoiceFake = 'true',
    [ValidateSet('true', 'false')][string]$PushFake = 'true',
    [ValidateSet('bedrock', 'anthropic')][string]$LlmProvider = 'bedrock',
    [string]$AnthropicModelId = 'claude-haiku-5-5',
    [string]$AnthropicModelId = 'claude-haiku-5-5',
    [string]$WebOrigin = 'http://localhost:3000',
    [string]$BudgetEmail = '',
    [switch]$FreePlan,
    [switch]$Bootstrap
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$infraRoot = Join-Path $repoRoot 'infra'
$pythonExe = Join-Path $infraRoot '.venv\Scripts\python.exe'
$buildRoot = [IO.Path]::GetFullPath((Join-Path $repoRoot 'backend\build\lambda'))
$env:AWS_PROFILE = $AwsProfile
$env:AWS_REGION = $Region
$env:AWS_DEFAULT_REGION = $Region
$env:AWS_PAGER = ''
$env:PYTHONUTF8 = '1'

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Executable failed with exit code $LASTEXITCODE. Stop here and read the error above."
    }
}

function Get-AwsJson {
    param([string[]]$AwsArgs)
    $result = & aws @AwsArgs --profile $AwsProfile --region $Region --output json
    if ($LASTEXITCODE -ne 0) { throw 'AWS command failed. Check the selected account, permissions and region.' }
    $json = $result | Out-String
    if ([string]::IsNullOrWhiteSpace($json)) { return $null }
    return ($json | ConvertFrom-Json)
}

function Get-StackOutputs {
    $stack = Get-AwsJson -AwsArgs @('cloudformation', 'describe-stacks', '--stack-name', 'Raasta')
    $values = @{}
    foreach ($entry in $stack.Stacks[0].Outputs) { $values[$entry.OutputKey] = $entry.OutputValue }
    return $values
}

function Assert-DeploymentReady {
    $identity = Get-AwsJson -AwsArgs @('sts', 'get-caller-identity')
    if ($FreePlan) {
        Write-Host 'Free-plan mode: Cedar authorization runs inside Lambda. Managed Verified Permissions is omitted.'
    } else {
        Write-Host 'Checking Verified Permissions access before rebuilding...'
        try {
            $null = Get-AwsJson -AwsArgs @('verifiedpermissions', 'list-policy-stores', '--max-results', '1')
        } catch {
            throw 'Verified Permissions access is blocked. Use -FreePlan for local Cedar authorization, or resolve the service-access restriction. No resources were changed by this check.'
        }
    }
    $failedStacks = Get-AwsJson -AwsArgs @('cloudformation', 'list-stacks', '--stack-status-filter', 'ROLLBACK_COMPLETE')
    if ($failedStacks.StackSummaries | Where-Object StackName -eq 'Raasta') {
        throw 'Raasta is ROLLBACK_COMPLETE from a failed first deployment. Review its resources, then delete that failed Raasta stack before retrying. Keep CDKToolkit.'
    }
    return $identity
}

function Remove-BuildPath {
    param([string]$Target)
    $absolute = [IO.Path]::GetFullPath($Target)
    $expected = [IO.Path]::GetFullPath((Join-Path $repoRoot 'backend\build\lambda'))
    if ($absolute -ne $expected -and -not $absolute.StartsWith($expected + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove a path outside the Lambda build directory: $absolute"
    }
    if (Test-Path -LiteralPath $absolute) { Remove-Item -LiteralPath $absolute -Recurse -Force }
}

function Initialize-Python {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first, then reopen PowerShell.' }
    if (-not (Test-Path -LiteralPath $pythonExe)) {
        Invoke-Checked -Executable 'uv' -Arguments @('venv', '--python', '3.12', (Join-Path $infraRoot '.venv'))
    }
    Invoke-Checked -Executable 'uv' -Arguments @(
        'pip', 'install', '--python', $pythonExe,
        '-r', (Join-Path $repoRoot 'backend\requirements-dev.txt'),
        '-r', (Join-Path $infraRoot 'requirements.txt')
    )
}

function Build-Lambda {
    Write-Host 'Building Linux ARM64 / Python 3.12 Lambda dependencies...'
    Remove-BuildPath -Target $buildRoot
    New-Item -ItemType Directory -Path $buildRoot -Force | Out-Null
    Invoke-Checked -Executable 'uv' -Arguments @(
        'pip', 'install', '--target', $buildRoot,
        '--python-platform', 'aarch64-manylinux2014', '--python-version', '3.12',
        '--only-binary', ':all:', '-r', (Join-Path $repoRoot 'backend\requirements.txt')
    )
    # Match build_lambda.sh: the Lambda runtime supplies these SDK packages.
    Remove-BuildPath -Target (Join-Path $buildRoot 'boto3')
    Remove-BuildPath -Target (Join-Path $buildRoot 'botocore')
    Copy-Item -LiteralPath (Join-Path $repoRoot 'backend\raasta') -Destination (Join-Path $buildRoot 'raasta') -Recurse
    Copy-Item -LiteralPath (Join-Path $repoRoot 'policies') -Destination (Join-Path $buildRoot 'policies') -Recurse
    New-Item -ItemType Directory -Path (Join-Path $buildRoot 'contracts') -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $repoRoot 'contracts\mocks') -Destination (Join-Path $buildRoot 'contracts\mocks') -Recurse
    $nativeCedar = Get-ChildItem -LiteralPath (Join-Path $buildRoot 'cedarpy') -Filter '*aarch64*.so'
    if (-not $nativeCedar) { throw 'The Lambda bundle is missing the Linux ARM64 Cedar library.' }
}

function Invoke-Cdk {
    param([string[]]$CdkArgs)
    # Explicit interpreter avoids the Windows Store python3 alias and does not require activation.
    $appCommand = '.venv\Scripts\python.exe -X utf8 app.py'
    $arguments = @('-y', 'aws-cdk@2') + $CdkArgs + @(
        '--app', $appCommand, '--profile', $AwsProfile,
        '--no-lookups',
        '-c', "region=$Region", '-c', "useMocks=$UseMocks",
        '-c', "voiceFake=$VoiceFake", '-c', "pushFake=$PushFake", '-c', "webOrigin=$WebOrigin", '-c', "llmProvider=$LlmProvider", '-c', "anthropicModelId=$AnthropicModelId",
        '-c', "anthropicModelId=$AnthropicModelId"
    )
    $engine = 'avp'
    if ($FreePlan) { $engine = 'local' }
    $arguments += @('-c', "authzEngine=$engine")
    if ($BudgetEmail) { $arguments += @('-c', "budgetEmail=$BudgetEmail") }
    Push-Location $infraRoot
    try { Invoke-Checked -Executable 'npx.cmd' -Arguments $arguments }
    finally { Pop-Location }
}

function New-HexKey {
    $bytes = New-Object byte[] 16
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([BitConverter]::ToString($bytes)).Replace('-', '').ToLowerInvariant()
}

function Set-RuntimeSecret {
    # Keep optional existing fields (report_to, demo_calls, etc.) and existing device/VAPID keys.
    $response = Get-AwsJson -AwsArgs @('secretsmanager', 'get-secret-value', '--secret-id', 'raasta/runtime')
    $secret = @{}
    try {
        $previous = $response.SecretString | ConvertFrom-Json
        if ($previous -isnot [pscustomobject]) { throw 'Initial non-JSON secret' }
        foreach ($property in $previous.PSObject.Properties) { $secret[$property.Name] = $property.Value }
    } catch { Write-Host 'Initializing the runtime JSON secret.' }

    foreach ($field in @(
        @('twilio_account_sid', 'Twilio Account SID'),
        @('twilio_from_number', 'Twilio outgoing number (E.164)'),
        @('ses_from', 'SES verified sender email')
    )) {
        $value = Read-Host ($field[1] + ' [Enter keeps existing value; blank Twilio is OK while voice is fake]')
        if ($value) { $secret[$field[0]] = $value }
        elseif (-not $secret.ContainsKey($field[0])) { $secret[$field[0]] = '' }
    }
    $token = Read-Host 'Twilio Auth Token [hidden; Enter keeps existing value]' -AsSecureString
    if ($token.Length -gt 0) { $secret['twilio_auth_token'] = ([Net.NetworkCredential]::new('', $token)).Password }
    elseif (-not $secret.ContainsKey('twilio_auth_token')) { $secret['twilio_auth_token'] = '' }
    if (-not $secret['device_key']) { $secret['device_key'] = New-HexKey }
    if (-not $secret['sim_key']) { $secret['sim_key'] = New-HexKey }
    if (-not $secret['vapid_private'] -or -not $secret['vapid_public']) {
        $vapidText = & npx.cmd -y web-push generate-vapid-keys --json
        if ($LASTEXITCODE -ne 0) { throw 'VAPID key generation failed.' }
        $vapid = $vapidText | Out-String | ConvertFrom-Json
        $secret['vapid_private'] = $vapid.privateKey
        $secret['vapid_public'] = $vapid.publicKey
    }
    if (-not $secret['vapid_subject']) {
        $contact = Read-Host 'Team contact email for Web Push'
        if (-not $contact) { throw 'A contact email is required for Web Push.' }
        $secret['vapid_subject'] = 'mailto:' + $contact
    }
    $temporaryFile = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($temporaryFile, ($secret | ConvertTo-Json -Depth 20), [Text.UTF8Encoding]::new($false))
        $null = Get-AwsJson -AwsArgs @(
            'secretsmanager', 'put-secret-value', '--secret-id', 'raasta/runtime',
            '--secret-string', ('file://' + $temporaryFile)
        )
    } finally { Remove-Item -LiteralPath $temporaryFile -Force }
    Write-Host 'Runtime secret saved. Retrieve device_key privately from Secrets Manager for OwnTracks.'
    Write-Host ('VAPID public key for the frontend: ' + $secret['vapid_public'])
}

function Set-DemoUsers {
    $values = Get-StackOutputs
    $pool = $values['UserPoolId']
    if (-not $pool) { throw 'The deployed stack did not return UserPoolId.' }
    $users = @(
        @('priya', 'priya@raasta.demo', @('family', 'familyadmin')),
        @('rohit', 'rohit@raasta.demo', @('family')),
        @('sharma-ji', 'sharmaji@raasta.demo', @('neighbour')),
        @('guard-1', 'guard1@raasta.demo', @('guard'))
    )
    Write-Host 'New passwords are printed once below. Keep them private. Existing passwords are preserved.'
    foreach ($row in $users) {
        $username = $row[0]
        # A missing user is expected; other AWS errors must not be mistaken for a missing user.
        $nativePreference = $ErrorActionPreference
        try {
            $ErrorActionPreference = 'Continue'
            $lookup = & aws cognito-idp admin-get-user --user-pool-id $pool --username $username `
                --profile $AwsProfile --region $Region --output json 2>&1
            $lookupExit = $LASTEXITCODE
        } finally { $ErrorActionPreference = $nativePreference }
        $password = '(unchanged)'
        if ($lookupExit -ne 0) {
            if (($lookup | Out-String) -notmatch 'UserNotFoundException') { throw "Could not inspect Cognito user $username. Check permissions." }
            $null = Get-AwsJson -AwsArgs @(
                'cognito-idp', 'admin-create-user', '--user-pool-id', $pool, '--username', $username,
                '--user-attributes', ('Name=email,Value=' + $row[1]), 'Name=email_verified,Value=true',
                '--message-action', 'SUPPRESS'
            )
            $password = (New-HexKey) + 'Aa1!'
            $null = Get-AwsJson -AwsArgs @(
                'cognito-idp', 'admin-set-user-password', '--user-pool-id', $pool, '--username', $username,
                '--password', $password, '--permanent'
            )
        }
        foreach ($group in $row[2]) {
            $null = Get-AwsJson -AwsArgs @(
                'cognito-idp', 'admin-add-user-to-group', '--user-pool-id', $pool,
                '--username', $username, '--group-name', $group
            )
        }
        $user = Get-AwsJson -AwsArgs @('cognito-idp', 'admin-get-user', '--user-pool-id', $pool, '--username', $username)
        $sub = ($user.UserAttributes | Where-Object Name -eq 'sub').Value
        Write-Host ("{0}: password={1}  cognito_sub={2}" -f $username, $password, $sub)
    }
}

Push-Location $repoRoot
try {
    switch ($Action) {
        'Secret' { Set-RuntimeSecret }
        'Users' { Set-DemoUsers }
        default {
            $identity = $null
            if ($Action -eq 'Deploy') { $identity = Assert-DeploymentReady }
            Initialize-Python
            Push-Location (Join-Path $repoRoot 'backend')
            try { Invoke-Checked -Executable $pythonExe -Arguments @('-X', 'utf8', '-m', 'pytest', '-q') }
            finally { Pop-Location }
            Build-Lambda
            if ($Action -eq 'Prepare') {
                Invoke-Cdk -CdkArgs @('synth', 'Raasta', '--quiet')
                Write-Host 'Local preparation passed. No AWS infrastructure was deployed.'
            } else {
                Write-Host ("Deploying to account {0}, region {1}, useMocks={2}" -f $identity.Account, $Region, $UseMocks)
                if ($Bootstrap) { Invoke-Cdk -CdkArgs @('bootstrap', ('aws://' + $identity.Account + '/' + $Region)) }
                # Keep CDK's normal approval prompt for permission changes visible to the operator.
                Invoke-Cdk -CdkArgs @('deploy', 'Raasta', '--outputs-file', 'outputs.json')
                $values = Get-StackOutputs
                foreach ($key in ($values.Keys | Sort-Object)) { Write-Host ("{0}={1}" -f $key, $values[$key]) }
                $health = Invoke-RestMethod -Uri ($values['ApiUrl'].TrimEnd('/') + '/health')
                $health | ConvertTo-Json
                Write-Host 'Save the deployed values in docs/STATUS.md; secrets and passwords stay private.'
            }
        }
    }
} finally { Pop-Location }
