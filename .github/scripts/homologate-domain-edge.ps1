# Windows PowerShell 5.1. Read-only HTTP checks; no Cloudflare, DNS or DAST writes.
[CmdletBinding()]
param(
    [string]$ReportPath = (Join-Path $env:TEMP ("edge-homologation-{0}.txt" -f [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss'))),
    [switch]$NoNetwork,
    [switch]$Sample
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$policy = Get-Content -LiteralPath (Join-Path $root '.github/security-edge-policy.json') -Raw | ConvertFrom-Json
if ($policy.targetHost -ne 'rodrioliveira.com' -or @($policy.htmlClasses.PSObject.Properties).Count -ne 5) {
    throw 'Unexpected policy host or CSP class count.'
}
$rows = New-Object 'System.Collections.Generic.List[string]'
function Add-Result([string]$message) { $script:rows.Add($message); Write-Output $message }
function Normalize-Csp([string]$value) {
    if (-not $value) { return '' }
    return ((($value -split ';' | ForEach-Object { ($_ -replace '\s+', ' ').Trim() } | Where-Object { $_ }) -join '; '))
}
function Header-Value($response, [string]$key) {
    if ($response.Headers.ContainsKey($key)) {
        $values = @($response.Headers[$key])
        if ($values.Count -gt 1) { return '[multiple]' }
        return [string]$values[0]
    }
    return ''
}
function Parse-HeaderBlock([string]$raw, [int]$exitCode) {
    $headers = @{}
    $status = '000'
    foreach ($line in ($raw -split "`r?`n")) {
        if ($line -match '^HTTP/\S+\s+(\d{3})') { $status = $Matches[1]; $headers = @{} }
        elseif ($line -match '^([A-Za-z0-9-]+):\s*(.*)$') {
            $key = $Matches[1].ToLowerInvariant()
            $value = $Matches[2].Trim()
            if ($headers.ContainsKey($key)) { $headers[$key] = @($headers[$key]) + @($value) }
            else { $headers[$key] = @($value) }
        }
    }
    return [pscustomobject]@{ ExitCode=$exitCode; Status=$status; Headers=$headers }
}
function Request-Headers([string]$route, [string]$method) {
    $uri = "https://$($policy.targetHost)$route"
    $arguments = @('--silent', '--show-error', '--max-time', '20', '--connect-timeout', '8', '--max-redirs', '0',
        '--dump-header', '-', '--output', 'NUL', '--write-out', 'EDGE_STATUS:%{http_code}',
        '--header', 'Origin: https://example.org')
    if ($method -eq 'HEAD') { $arguments += '--head' }
    $arguments += $uri
    $oldPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $raw = @(& curl.exe @arguments 2>$null) -join "`n"
        $exitCode = $LASTEXITCODE
    } finally { $ErrorActionPreference = $oldPreference }
    return Parse-HeaderBlock $raw $exitCode
}
function Compare-Csp($response, [string]$candidate) {
    $actual = Header-Value $response 'content-security-policy-report-only'
    if (-not $actual) { return 'absent' }
    if ($actual -eq '[multiple]') { return 'multiple' }
    if ((Normalize-Csp $actual) -ceq (Normalize-Csp $candidate)) { return 'match' }
    return 'different'
}
function Check-Route([string]$route, [string]$className, [string]$method) {
    $response = Request-Headers $route $method
    if ($response.ExitCode -ne 0) { Add-Result "$method $route | ERROR: request failed (curl exit $($response.ExitCode))"; return }
    $baseline = @()
    foreach ($header in $policy.baselineRule.headers.PSObject.Properties) {
        $actual = Header-Value $response $header.Name.ToLowerInvariant()
        $baseline += "$( $header.Name )=$(if ($actual -eq $header.Value) {'match'} elseif ($actual) {'different'} else {'absent'})"
    }
    $permissions = if ((Header-Value $response 'permissions-policy') -eq $policy.permissionsPolicyRule.value) { 'match' } else { 'different/absent' }
    $csp = 'n/a'
    if ($className) {
        $candidate = $policy.htmlClasses.$className.reportOnlyCsp -replace '; upgrade-insecure-requests(?=;|$)', ''
        $csp = Compare-Csp $response $candidate
    }
    $enforced = if (Header-Value $response 'content-security-policy') { 'present' } else { 'absent' }
    $acao = if (Header-Value $response 'access-control-allow-origin') { 'present' } else { 'absent' }
    $mime = (Header-Value $response 'content-type') -replace '[^a-zA-Z0-9;/+._= -]', ''
    $hsts = if ((Header-Value $response 'strict-transport-security') -eq $policy.hsts.observed) { 'match' } else { 'different/absent' }
    Add-Result "$method $route | HTTP=$($response.Status) MIME=$mime | $($baseline -join ', ') | Permissions=$permissions CSP-RO=$csp CSP-enforced=$enforced ACAO=$acao HSTS=$hsts"
}
try {
    Add-Result "UTC=$([DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')) policy=working-tree domain=$($policy.targetHost)"
    Add-Result 'Observations are HTTP samples, not proof of dashboard rule state or browser behavior.'
    if ($NoNetwork) { Add-Result 'NoNetwork: requests skipped.' }
    else {
        foreach ($group in $policy.htmlClasses.PSObject.Properties) {
            $routes = @($group.Value.paths)
            if ($Sample) { $routes = @($routes[0]) }
            foreach ($route in $routes) {
                Check-Route $route $group.Name 'GET'
                Check-Route $route $group.Name 'HEAD'
                if ($route.EndsWith('/')) { Check-Route ($route + 'index.html') '' 'GET' }
            }
        }
        $resources = @('/sw.js', '/site.webmanifest', '/sitemap.xml', '/robots.txt',
            '/.well-known/ard.json', '/.well-known/ai-catalog.json', '/newsletter/feed.xml',
            '/assets/js/webmcp.js', '/assets/js/webmcp-tools.mjs', '/assets/brand/android-icon-192x192.png')
        if ($Sample) { $resources = @('/sw.js', '/sitemap.xml') }
        foreach ($route in $resources) {
            Check-Route $route '' 'GET'
        }
    }
    Add-Result 'Manual gates: dashboard state and quota; browser CSP/Trusted Types/PWA/Push/WebMCP; CORS consumers; certificates; DAST after hardening.'
} finally {
    $rows | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    Write-Output "Sanitized report: $ReportPath"
}
