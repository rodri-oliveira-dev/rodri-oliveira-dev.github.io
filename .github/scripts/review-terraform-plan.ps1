<#
Read the exact private Terraform plan before approving its GitHub Environment.
Requires Azure CLI login with read-only access to the dedicated plan container and
Terraform 1.17.2. Destination must be a new directory outside any Git checkout.
#>
param(
    [Parameter(Mandatory)][ValidateSet('workload', 'diagnostics')][string]$Scope,
    [Parameter(Mandatory)][ValidatePattern('^[1-9][0-9]*$')][string]$RunId,
    [Parameter(Mandatory)][ValidatePattern('^[1-9][0-9]*$')][string]$Attempt,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedSha,
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9]{3,24}$')][string]$StorageAccount,
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9-]{3,63}$')][string]$Container,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$ExpectedPlanSha256,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$ExpectedManifestSha256,
    [Parameter(Mandatory)][ValidatePattern('^[0-9TZ:.+-]{15,50}$')][string]$ExpectedManifestVersion,
    [Parameter(Mandatory)][string]$Destination
)

$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $Destination) { throw 'Destination must not exist.' }
$full = [IO.Path]::GetFullPath($Destination)
$probe = [IO.DirectoryInfo]::new($full)
while ($null -ne $probe) {
    if ($probe.Exists -and ($probe.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Destination ancestry must not contain links or junctions.'
    }
    if (Test-Path -LiteralPath (Join-Path $probe.FullName '.git')) {
        throw 'Destination must be outside the Git checkout.'
    }
    $probe = $probe.Parent
}
New-Item -ItemType Directory -Path $full -ErrorAction Stop | Out-Null
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$acl = Get-Acl -LiteralPath $full
$acl.SetAccessRuleProtection($true, $false)
$rule = New-Object Security.AccessControl.FileSystemAccessRule($identity, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
$acl.AddAccessRule($rule)
Set-Acl -LiteralPath $full -AclObject $acl

$prefix = "$RunId/$Attempt/$Scope"
$manifestName = "$prefix/manifest.json"
$planName = "$prefix/plan.tfplan"
$manifestPath = Join-Path $full 'manifest.json'
$planPath = Join-Path $full 'plan.tfplan'
$reviewPath = Join-Path $full 'plan-review.txt'
$reviewJson = Join-Path $full 'plan-review.json'

az storage blob download --account-name $StorageAccount --container-name $Container --name $manifestName --version-id $ExpectedManifestVersion --auth-mode login --file $manifestPath --overwrite false --no-progress -o none 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Private manifest download failed.' }
$manifestDigest = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($manifestDigest -ne $ExpectedManifestSha256) { throw 'Manifest digest differs from the Plan job summary.' }
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($manifest.GITHUB_RUN_ID -ne $RunId -or $manifest.GITHUB_RUN_ATTEMPT -ne $Attempt -or $manifest.scope -ne $Scope -or $manifest.GITHUB_SHA -ne $ExpectedSha) {
    throw 'Manifest run context differs from the reviewed job.'
}
if ([DateTimeOffset]::UtcNow -ge [DateTimeOffset]::Parse($manifest.expires_at)) { throw 'Plan expired; request a new run.' }
if ($manifest.plan_sha256 -ne $ExpectedPlanSha256 -or -not $manifest.plan_version) { throw 'Plan identity differs from the Plan job summary.' }
if ($manifest.schema -ne 2 -or $manifest.observation.managed -cnotmatch '^[a-f0-9]{64}$' -or $manifest.observation.data -cnotmatch '^[a-f0-9]{64}$') {
    throw 'Plan observation is absent or incompatible. Request a new protected dispatch.'
}
az storage blob download --account-name $StorageAccount --container-name $Container --name $planName --version-id $manifest.plan_version --auth-mode login --file $planPath --overwrite false --no-progress -o none 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Approved plan version could not be downloaded.' }
$planDigest = (Get-FileHash -LiteralPath $planPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($planDigest -ne $ExpectedPlanSha256) { throw 'Binary plan digest differs from the Plan job summary.' }

$env:OTEL_TRACES_EXPORTER = 'none'
$env:OTEL_METRICS_EXPORTER = 'none'
$env:OTEL_LOGS_EXPORTER = 'none'
$env:OTEL_EXPORTER_OTLP_PROTOCOL = 'http/protobuf'
$version = (terraform version -json | ConvertFrom-Json).terraform_version
if ($LASTEXITCODE -ne 0 -or $version -ne $manifest.terraform_version) { throw 'Install the Terraform version recorded in the manifest.' }
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$rootRelative = if ($Scope -eq 'workload') { 'infra/terraform' } else { 'infra/terraform/diagnostics' }
$archivePath = Join-Path $full 'approved-source.zip'
$sourcePath = Join-Path $full 'approved-source'
git -C $repoRoot archive --format=zip --output=$archivePath $ExpectedSha -- $rootRelative 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Approved Git revision is unavailable locally.' }
Expand-Archive -LiteralPath $archivePath -DestinationPath $sourcePath -ErrorAction Stop
$terraformRoot = Join-Path $sourcePath $rootRelative
if (-not (Test-Path -LiteralPath (Join-Path $terraformRoot '.terraform.lock.hcl'))) { throw 'Provider lockfile is missing.' }
$initLog = Join-Path $full 'provider-init.log'
terraform "-chdir=$terraformRoot" init -backend=false -lockfile=readonly -input=false -no-color *> $initLog
if ($LASTEXITCODE -ne 0) { throw 'Private provider initialization failed; inspect the private log.' }
$showLog = Join-Path $full 'show.log'
terraform "-chdir=$terraformRoot" show -no-color $planPath > $reviewPath 2> $showLog
if ($LASTEXITCODE -ne 0) { throw 'Terraform could not render the reviewed binary plan.' }
terraform "-chdir=$terraformRoot" show -json $planPath > $reviewJson 2>> $showLog
if ($LASTEXITCODE -ne 0) { throw 'Terraform could not render the private plan JSON.' }
Write-Host "Verified $Scope plan for SHA $($manifest.GITHUB_SHA), run $RunId/$Attempt."
Write-Host "Binary SHA-256: $planDigest"
Write-Host "Private review file: $reviewPath"
Write-Host "Private plan JSON: $reviewJson"
Write-Host 'Review resource_drift, prior_state, resource_changes and output_changes privately. Approve only the matching GitHub Environment attempt before expiry.'
Write-Host 'The plan and text may contain secrets. Keep this directory private and remove it after the review retention period.'
