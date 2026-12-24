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
if ($policy.targetHost -cne 'rodrioliveira.com') {
    throw 'Unexpected policy host.'
}
$expectedCspClasses = @('notFound', 'notificationGateway', 'institutional', 'resume', 'offline', 'redirect')
$actualCspClasses = @($policy.htmlClasses.PSObject.Properties.Name)
$missingCspClasses = @($expectedCspClasses | Where-Object { $actualCspClasses -cnotcontains $_ })
$unexpectedCspClasses = @($actualCspClasses | Where-Object { $expectedCspClasses -cnotcontains $_ })
if ($missingCspClasses.Count -gt 0 -or $unexpectedCspClasses.Count -gt 0) {
    throw "CSP class contract mismatch: missing=$($missingCspClasses -join ','); unexpectedCount=$($unexpectedCspClasses.Count)."
}
$rows = New-Object 'System.Collections.Generic.List[string]'
function Add-Result([string]$message) { $script:rows.Add($message); Write-Output $message }
function Add-Control([string]$state, [string]$control, [string]$route, [string]$detail) {
    if ($state -notin @('PASS', 'FAIL', 'PENDENTE')) { throw 'Invalid control state.' }
    Add-Result "$state | $control | $route | $detail"
}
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
function Request-Headers([string]$route, [string]$method, [string]$scheme = 'https', [string]$hostName = 'rodrioliveira.com') {
    if ($scheme -notin @('http', 'https') -or $hostName -notin @('rodrioliveira.com', 'www.rodrioliveira.com', 'rodri-oliveira-dev.github.io') -or $route -notmatch '^/[a-zA-Z0-9/._?=&-]*$' -or $route.Contains('..')) {
        throw 'Unsafe probe URL.'
    }
    $uri = "${scheme}://${hostName}$route"
    $arguments = @('--silent', '--show-error', '--max-time', '20', '--connect-timeout', '8', '--max-redirs', '0',
        '--dump-header', '-', '--output', 'NUL',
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
function Expected-Mime([string]$route) {
    if ($route -match '\.js$|\.mjs$') { return 'javascript' }
    if ($route -match '\.pdf$') { return 'application/pdf' }
    if ($route -match '\.vcf$') { return 'vcard' }
    if ($route -match '\.md$') { return 'markdown' }
    if ($route -match '\.json$|\.webmanifest$') { return 'json' }
    if ($route -match '\.xml$') { return 'xml' }
    if ($route -match '\.txt$') { return 'text/plain' }
    if ($route -match '\.png$') { return 'image/png' }
    return 'text/html'
}
function Check-Redirect([string]$route, [string]$scheme = 'http', [string]$hostName = 'rodrioliveira.com', [string]$method = 'GET', [string]$destinationRoute = $route) {
    $response = Request-Headers $route $method $scheme $hostName
    $location = Header-Value $response 'location'
    $expected = "https://$($policy.targetHost)$destinationRoute"
    $state = if ($response.ExitCode -eq 0 -and $response.Status -in @('301', '308') -and $location -ceq $expected) { 'PASS' } else { 'FAIL' }
    Add-Control $state 'Canonical redirect' "$method ${scheme}://$hostName$route" "status=$($response.Status); curlExit=$($response.ExitCode); exactLocation=$(if ($location -ceq $expected) {'yes'} else {'no'})"
    if ($scheme -eq 'http') {
        if ($state -ne 'PASS') {
            Add-Control 'PENDENTE' 'HSTS HTTP scope' "$hostName$route" 'No verified redirect response'
        } elseif (Header-Value $response 'strict-transport-security') {
            Add-Control 'FAIL' 'HSTS HTTP scope' "$hostName$route" 'HSTS emitted on HTTP'
        } else { Add-Control 'PASS' 'HSTS HTTP scope' "$hostName$route" 'HSTS absent on HTTP' }
    }
}
function Check-Tls([string]$version) {
    if ($version -notin @('1.2', '1.3')) { throw 'Unreviewed TLS version.' }
    $arguments = @('--silent', '--show-error', '--max-time', '15', '--max-redirs', '0', '--head',
        "--tlsv$version", '--tls-max', $version, '--output', 'NUL', '--write-out', '%{http_code} %{ssl_verify_result}',
        "https://$($policy.targetHost)/")
    $oldPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $result = @(& curl.exe @arguments 2>$null) -join ''
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $oldPreference }
    Add-Control $(if ($code -eq 0 -and $result -eq '200 0') {'PASS'} else {'FAIL'}) "TLS $version" '/' "curlExit=$code; certificateVerified=$(if ($result -match ' 0$') {'yes'} else {'no'})"
}
function Check-Cors($response, [string]$route, [string]$method, [string]$className = '') {
    $acao = Header-Value $response 'access-control-allow-origin'
    if (($className -and $className -cne 'notFound' -and $response.Status -eq '200' -and (Expected-Mime $route) -eq 'text/html') -or
        (@($policy.corsHtmlRule.legacyRestrictedPaths) -ccontains $route)) {
        $present = $response.Headers.ContainsKey('access-control-allow-origin')
        Add-Control $(if ($present) {'FAIL'} else {'PASS'}) 'CORS removal scope' "$method $route" $(if ($present) {'ACAO present on restricted route'} else {'ACAO absent'})
    } elseif (@($policy.corsPositiveControls) -ccontains $route) {
        Add-Control $(if ($acao -ceq '*') {'PASS'} else {'FAIL'}) 'CORS positive control' "$method $route" $(if ($acao -ceq '*') {'ACAO wildcard preserved'} else {'Expected ACAO wildcard absent or changed'})
    } else {
        Add-Result "OBS | CORS outside contract | $method $route | $(if ($acao) {'ACAO present'} else {'ACAO absent'})"
    }
}
function Check-Route([string]$route, [string]$className, [string]$method, [string]$expectedStatus = '200') {
    $response = Request-Headers $route $method
    if ($response.ExitCode -ne 0 -or $response.Status -ne $expectedStatus) {
        Add-Control 'FAIL' 'HTTPS response' "$method $route" "status=$($response.Status); expected=$expectedStatus; curlExit=$($response.ExitCode)"; return
    }
    Add-Control 'PASS' 'HTTPS response' "$method $route" "status=$expectedStatus; TLS verified by curl"
    if ($expectedStatus -eq '404') {
        Add-Control $(if (Header-Value $response 'location') {'FAIL'} else {'PASS'}) '404 original URL' "$method $route" 'Location must be absent'
    }
    foreach ($header in $policy.baselineRule.headers.PSObject.Properties) {
        $actual = Header-Value $response $header.Name.ToLowerInvariant()
        Add-Control $(if ($actual -ceq $header.Value) {'PASS'} else {'FAIL'}) $header.Name "$method $route" $(if ($actual) {'observed'} else {'absent'})
    }
    $permissions = Header-Value $response 'permissions-policy'
    Add-Control $(if ($permissions -ceq $policy.permissionsPolicyRule.value) {'PASS'} else {'FAIL'}) 'Permissions-Policy' "$method $route" $(if ($permissions) {'observed'} else {'absent'})
    if ($className) {
        $expectedCsp = $policy.htmlClasses.$className.enforcementCsp
        $candidate = $expectedCsp -replace '; upgrade-insecure-requests(?=;|$)', ''
        $csp = Compare-Csp $response $candidate
        $enforced = Header-Value $response 'content-security-policy'
        $enforcementState = if (-not $enforced) {'FAIL'} elseif ($enforced -eq '[multiple]') {'FAIL'} elseif ((Normalize-Csp $enforced) -ceq (Normalize-Csp $expectedCsp)) {'PASS'} else {'FAIL'}
        $reportOnlyState = if ($csp -eq 'absent' -and $enforcementState -eq 'PASS') {'PASS'} elseif ($csp -eq 'absent' -or $csp -eq 'match') {'PENDENTE'} else {'FAIL'}
        Add-Control $reportOnlyState "CSP Report-Only $className" "$method $route" $csp
        Add-Control $enforcementState "CSP enforcement $className" "$method $route" $(if ($enforced) {'observed value compared to policy; browser validation still required'} else {'absent; expected enforcement missing'})
    }
    Check-Cors $response $route $method $className
    if (@($policy.discoveryRule.paths) -ccontains $route) {
        $link = Header-Value $response 'link'
        Add-Control $(if ($link -ceq $policy.discoveryRule.value) {'PASS'} else {'FAIL'}) 'Agent discovery Link' "$method $route" $(if ($link -ceq $policy.discoveryRule.value) {'Expected discovery relation present'} else {'Missing, duplicate or divergent Link'})
    }
    $mime = Header-Value $response 'content-type'
    $expectedMime = Expected-Mime $route
    $mimeMatches = if ($expectedMime -eq 'text/html') { ($mime -split ';', 2)[0].Trim() -eq $expectedMime }
        else { $mime -like "*$expectedMime*" }
    Add-Control $(if ($mimeMatches) {'PASS'} else {'FAIL'}) 'MIME' "$method $route" "expected=$expectedMime"
    $hsts = Header-Value $response 'strict-transport-security'
    Add-Control $(if ($hsts -ceq $policy.hsts.observed) {'PASS'} else {'FAIL'}) 'HSTS HTTPS' "$method $route" $(if ($hsts) {'observed value compared to policy'} else {'absent'})
    $cache = Header-Value $response 'cache-control'
    Add-Control $(if ($cache) {'PASS'} else {'PENDENTE'}) 'Cache-Control' "$method $route" $(if ($cache) {'present; resource-specific review required'} else {'absent'})
}
function Get-RouteChecks([switch]$SampleMode) {
    foreach ($group in $policy.htmlClasses.PSObject.Properties) {
        $routes = @($group.Value.paths)
        if ($SampleMode) { $routes = @($routes[0]) }
        foreach ($route in $routes) {
            foreach ($method in @('GET', 'HEAD')) {
                [pscustomobject]@{ Route=$route; ClassName=$group.Name; Method=$method; Status='200' }
                if ($route.EndsWith('/')) {
                    [pscustomobject]@{ Route=($route + 'index.html'); ClassName=$group.Name; Method=$method; Status='200' }
                }
            }
        }
    }
    $missingPath = '__edge-contract-probe__/'
    $articleRoutes = foreach ($prefix in $policy.htmlClasses.institutional.pathPrefixes) {
        if ($SampleMode) { $prefix; continue }
        $directory = Join-Path $root $prefix.Trim('/')
        Get-ChildItem -LiteralPath $directory -Filter 'index.html' -File -Recurse | ForEach-Object {
            $relative = $_.FullName.Substring($root.Length).Replace('\', '/')
            $relative
            $relative.Substring(0, $relative.Length - 'index.html'.Length)
        }
    }
    foreach ($method in @('GET', 'HEAD')) {
        [pscustomobject]@{ Route=('/' + $missingPath); ClassName='notFound'; Method=$method; Status='404' }
        foreach ($prefix in $policy.htmlClasses.institutional.pathPrefixes) {
            # The existing editorial prefix keeps precedence over the general 404 header.
            [pscustomobject]@{ Route=($prefix + $missingPath); ClassName='institutional'; Method=$method; Status='404' }
        }
        foreach ($route in $articleRoutes) {
            [pscustomobject]@{ Route=$route; ClassName='institutional'; Method=$method; Status='200' }
        }
        foreach ($route in @('/publicacoes/', '/publicacoes/index.html')) {
            [pscustomobject]@{ Route=$route; ClassName='notFound'; Method=$method; Status='404' }
        }
    }
    $resources = @('/sw.js', '/site.webmanifest', '/assets/brand/android-icon-192x192.png') + @($policy.corsPositiveControls)
    if ($SampleMode) { $resources = @('/sw.js', '/site.webmanifest', '/llms.txt', '/.well-known/ard.json', '/sitemap.xml') }
    foreach ($route in $resources) {
        foreach ($method in @('GET', 'HEAD')) {
            $className = ''
            if ($route -cin @('/artigos/feed.xml', '/en/articles/feed.xml', '/es/articulos/feed.xml')) { $className = 'institutional' }
            [pscustomobject]@{ Route=$route; ClassName=$className; Method=$method; Status='200' }
        }
    }
}
try {
    Add-Result "UTC=$([DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')) policy=working-tree domain=$($policy.targetHost)"
    Add-Result 'Observations are HTTP samples, not proof of dashboard rule state or browser behavior.'
    if ($NoNetwork) { Add-Result 'NoNetwork: requests skipped.' }
    else {
        foreach ($route in @('/', '/en/', '/es/', '/curriculo/', '/en/resume/', '/es/curriculo/', '/notificacoes/?check=1')) {
            Check-Redirect $route
        }
        Check-Redirect '/en/?check=1' 'http' 'www.rodrioliveira.com'
        Check-Redirect '/en/?check=1' 'https' 'www.rodrioliveira.com'
        Check-Redirect '/en/resume/?check=1' 'https' 'rodri-oliveira-dev.github.io'
        foreach ($route in @('/en', '/es', '/artigos', '/en/articles', '/es/articulos', '/curriculo', '/notificacoes')) {
            foreach ($method in @('GET', 'HEAD')) {
                Check-Redirect $route 'https' $policy.targetHost $method "$route/"
            }
        }
        Check-Tls '1.2'
        Check-Tls '1.3'
        foreach ($check in @(Get-RouteChecks -SampleMode:$Sample)) {
            Check-Route $check.Route $check.ClassName $check.Method $check.Status
        }
    }
    $rulesPath = "$ReportPath.rules.txt"
    if (Get-Command node -ErrorAction SilentlyContinue) {
        $oldPreference = $ErrorActionPreference
        try {
            $ErrorActionPreference = 'Continue'
            $generated = @(& node (Join-Path $root '.github/scripts/print-security-edge-rules.cjs') 2>$null)
            $generatorExitCode = $LASTEXITCODE
        } finally { $ErrorActionPreference = $oldPreference }
        if ($generatorExitCode -eq 0) {
            $generated | Set-Content -LiteralPath $rulesPath -Encoding UTF8
            Add-Control 'PENDENTE' 'Manual rule comparison' '-' 'Reference expressions and values saved in companion .rules.txt; full dashboard comparison still pending'
        } else { Add-Control 'FAIL' 'Manual rule comparison' '-' 'Policy generator failed' }
    } else { Add-Control 'PENDENTE' 'Manual rule comparison' '-' 'Node unavailable; run print-security-edge-rules.cjs separately' }
    Add-Control 'PENDENTE' 'Manual gates' '-' 'See the Cloudflare runbook for maintainer evidence, dashboard verification and HSTS decisions.'
} finally {
    $rows | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    Write-Output "Sanitized report: $(Split-Path -Leaf $ReportPath) (in the configured report directory)"
}
