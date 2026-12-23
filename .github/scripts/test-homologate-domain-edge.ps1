# Regression for the read-only edge homologation script. No network calls.
$ErrorActionPreference = 'Stop'
$testRoot = Join-Path $env:TEMP ('edge-homologation-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testRoot | Out-Null
try {
$reportPath = Join-Path $testRoot 'report.txt'
. (Join-Path $PSScriptRoot 'homologate-domain-edge.ps1') -NoNetwork -ReportPath $reportPath | Out-Null
$candidate = "trusted-types pwa-worker; script-src 'self'"
$single = Parse-HeaderBlock "HTTP/1.1 200 OK`r`nContent-Security-Policy-Report-Only: $candidate`r`n" 0
if ((Compare-Csp $single $candidate) -ne 'match') { throw 'Matching CSP was not recognized.' }
$differentCase = Parse-HeaderBlock "HTTP/1.1 200 OK`r`nContent-Security-Policy-Report-Only: trusted-types PWA-WORKER; script-src 'self'`r`n" 0
if ((Compare-Csp $differentCase $candidate) -ne 'different') { throw 'Trusted Types policy names must be case sensitive.' }
$multiple = Parse-HeaderBlock "HTTP/1.1 200 OK`r`nContent-Security-Policy-Report-Only: default-src 'none'`r`nContent-Security-Policy-Report-Only: $candidate`r`n" 0
if ((Compare-Csp $multiple $candidate) -ne 'multiple') { throw 'Repeated CSP headers must not be silently accepted.' }
if ((Expected-Mime '/curriculo/rodrigo-de-oliveira.pdf') -ne 'application/pdf' -or
    (Expected-Mime '/assets/contact/rodrigo-de-oliveira.vcf') -ne 'vcard' -or
    (Expected-Mime '/.well-known/agent-skills/discover-portfolio/SKILL.md') -ne 'markdown') {
    throw 'Public resource MIME classes changed unexpectedly.'
}
if ($policy.hsts.expression -ne '(http.host eq "rodrioliveira.com" and ssl)') {
    throw 'HSTS edge rule must be limited to the canonical HTTPS host.'
}
$expectedCors = @('/', '/notificacoes/', '/case-studies/adr-guard/', '/case-studies/dapper-fluentmap/', '/case-studies/dotnet-observability-lab/', '/case-studies/engenharia-dotnet/', '/case-studies/portfolio/', '/case-studies/reliable-webhooks/', '/case-studies/repo-control-center/', '/en/', '/en/case-studies/adr-guard/', '/en/case-studies/dapper-fluentmap/', '/en/case-studies/dotnet-observability-lab/', '/en/case-studies/engenharia-dotnet/', '/en/case-studies/portfolio/', '/en/case-studies/reliable-webhooks/', '/en/case-studies/repo-control-center/', '/en/services/', '/es/', '/es/case-studies/adr-guard/', '/es/case-studies/dapper-fluentmap/', '/es/case-studies/dotnet-observability-lab/', '/es/case-studies/engenharia-dotnet/', '/es/case-studies/portfolio/', '/es/case-studies/reliable-webhooks/', '/es/case-studies/repo-control-center/', '/es/servicios/', '/privacidade-web-push/', '/servicos/', '/curriculo/', '/en/resume/', '/es/curriculo/', '/offline.html', '/en/offline.html', '/es/offline.html', '/pt-br/', '/publicacoes/', '/publicacoes/index.html', '/en/publications/', '/en/publications/index.html', '/es/publicaciones/', '/es/publicaciones/index.html', '/site.webmanifest', '/sw.js', '/biblioteca-offline/', '/en/offline-library/', '/es/biblioteca-offline/')
if (@($policy.corsHtmlRule.paths).Count -ne $expectedCors.Count) { throw 'CORS route count changed.' }
foreach ($route in $expectedCors) {
    if (@($policy.corsHtmlRule.paths) -cnotcontains $route) { throw 'CORS exact route missing.' }
}
if (@($policy.corsHtmlRule.paths) -ccontains '/.well-known/ard.json') { throw 'Machine-readable CORS was widened.' }
if ($policy.hsts.observed -cne 'max-age=2592000') { throw 'Unexpected HSTS baseline.' }
$expectedClasses = @('notFound', 'notificationGateway', 'institutional', 'resume', 'offline', 'redirect')
$fullChecks = @(Get-RouteChecks)
$sampleChecks = @(Get-RouteChecks -SampleMode)
foreach ($className in $expectedClasses) {
    $classRoutes = @($fullChecks | Where-Object { $_.ClassName -ceq $className })
    if ($classRoutes.Count -eq 0) { throw "Missing class coverage: $className" }
    $firstRoute = @($policy.htmlClasses.$className.paths)[0]
    foreach ($method in @('GET', 'HEAD')) {
        if (@($sampleChecks | Where-Object { $_.ClassName -ceq $className -and $_.Route -ceq $firstRoute -and $_.Method -ceq $method }).Count -ne 1) {
            throw "Sample class coverage changed: $className $method"
        }
    }
}
if ($sampleChecks.Count -ge $fullChecks.Count) { throw 'Sample must remain smaller than full coverage.' }
foreach ($method in @('GET', 'HEAD')) {
    foreach ($checks in @(,@($fullChecks); ,@($sampleChecks))) {
        if (@($checks | Where-Object { $_.Route -ceq '/__edge-contract-probe__/' -and $_.ClassName -ceq 'notFound' -and $_.Method -ceq $method -and $_.Status -eq '404' }).Count -ne 1) {
            throw "Missing HTML 404 probe: $method"
        }
        foreach ($prefix in @('/artigos/', '/en/articles/', '/es/articulos/')) {
            $missingRoute = $prefix + '__edge-contract-probe__/'
            if (@($checks | Where-Object { $_.Route -ceq $prefix -and $_.ClassName -ceq 'institutional' -and $_.Method -ceq $method -and $_.Status -eq '200' }).Count -ne 1 -or
                @($checks | Where-Object { $_.Route -ceq $missingRoute -and $_.ClassName -ceq 'institutional' -and $_.Method -ceq $method -and $_.Status -eq '404' }).Count -ne 1) {
                throw "Article prefix coverage changed: $method $prefix"
            }
        }
    }
}
foreach ($route in $expectedCors) {
    foreach ($method in @('GET', 'HEAD')) {
        if (@($fullChecks | Where-Object { $_.Route -ceq $route -and $_.Method -ceq $method }).Count -ne 1) {
            throw "Full CORS route coverage changed: $method $route"
        }
    }
}
foreach ($route in @('/publicacoes/', '/publicacoes/index.html')) {
    foreach ($method in @('GET', 'HEAD')) {
        if (@($fullChecks | Where-Object { $_.Route -ceq $route -and $_.Method -ceq $method -and $_.Status -eq '404' }).Count -ne 1) {
            throw "Retired route must expect 404: $method $route"
        }
    }
}
foreach ($route in @('/en/publications/index.html', '/es/publicaciones/index.html',
        '/biblioteca-offline/', '/en/offline-library/', '/es/biblioteca-offline/',
        '/curriculo/', '/en/resume/', '/es/curriculo/', '/offline.html', '/en/offline.html', '/es/offline.html',
        '/site.webmanifest', '/sw.js')) {
    if (@($fullChecks | Where-Object { $_.Route -ceq $route }).Count -ne 2) { throw "Full route coverage changed: $route" }
}
if (@($fullChecks | Where-Object { $_.Route -ceq '/notificacoes/' -and $_.ClassName -ceq 'notificationGateway' }).Count -ne 2) {
    throw 'Gateway GET/HEAD class association changed.'
}
$noNetworkReport = Get-Content -LiteralPath $reportPath -Raw
if ($noNetworkReport -notmatch 'NoNetwork: requests skipped' -or $noNetworkReport -notmatch 'PENDENTE \| Manual gates' -or
    $noNetworkReport -match 'PASS \| HTTPS response|FAIL \| HTTPS response' -or
    $noNetworkReport.Contains($policy.htmlClasses.notificationGateway.enforcementCsp) -or
    $noNetworkReport -notmatch 'not proof of dashboard rule state') {
    throw 'NoNetwork evidence semantics or sanitization changed.'
}
if (-not (Test-Path -LiteralPath "$reportPath.rules.txt")) { throw 'Private rules companion was not generated.' }
$gatewayHeaders = @{}
foreach ($header in $policy.baselineRule.headers.PSObject.Properties) {
    $gatewayHeaders[$header.Name.ToLowerInvariant()] = @([string]$header.Value)
}
$gatewayHeaders['content-security-policy'] = @([string]$policy.htmlClasses.notificationGateway.enforcementCsp)
$gatewayHeaders['content-type'] = @('text/html; charset=utf-8')
$gatewayHeaders['strict-transport-security'] = @([string]$policy.hsts.observed)
$gatewayHeaders['cache-control'] = @('public, max-age=60')
$script:mockResponse = [pscustomobject]@{ ExitCode=0; Status='200'; Headers=$gatewayHeaders }
function Request-Headers { return $script:mockResponse }
foreach ($method in @('GET', 'HEAD')) {
    $gatewayResults = @(Check-Route '/notificacoes/' 'notificationGateway' $method)
    if (@($gatewayResults | Where-Object { $_ -notmatch '^PASS \|' }).Count -ne 0 -or
        @($gatewayResults | Where-Object { $_ -match '^PASS \| CSP enforcement notificationGateway \|' }).Count -ne 1 -or
        @($gatewayResults | Where-Object { $_ -match '^PASS \| CSP Report-Only notificationGateway \|' }).Count -ne 1 -or
        @($gatewayResults | Where-Object { $_ -match '^PASS \| CORS removal scope \|' }).Count -ne 1) {
        throw "Gateway header validation changed: $method"
    }
}
$gatewayHeaders['content-security-policy'] = @(($policy.htmlClasses.notificationGateway.enforcementCsp -replace 'trusted-types [^;]+', 'trusted-types changed'))
if (-not (@(Check-Route '/notificacoes/' 'notificationGateway' 'GET') -match '^FAIL \| CSP enforcement notificationGateway')) {
    throw 'Trusted Types divergence was not rejected.'
}
$gatewayHeaders['content-security-policy'] = @(($policy.htmlClasses.notificationGateway.enforcementCsp -replace '; frame-ancestors [^;]+', ''))
if (-not (@(Check-Route '/notificacoes/' 'notificationGateway' 'HEAD') -match '^FAIL \| CSP enforcement notificationGateway')) {
    throw 'Missing frame-ancestors was not rejected.'
}
$gatewayHeaders['content-security-policy'] = @([string]$policy.htmlClasses.notificationGateway.enforcementCsp)
$gatewayHeaders['content-security-policy-report-only'] = @('default-src none')
if (-not (@(Check-Route '/notificacoes/' 'notificationGateway' 'GET') -match '^FAIL \| CSP Report-Only notificationGateway')) {
    throw 'Unexpected Report-Only was not rejected.'
}
$gatewayHeaders.Remove('content-security-policy-report-only')
$script:mockResponse.Status = '404'
foreach ($method in @('GET', 'HEAD')) {
    foreach ($className in @('notFound', 'institutional')) {
        $route = if ($className -eq 'notFound') { '/__edge-contract-probe__/' } else { '/artigos/__edge-contract-probe__/' }
        $gatewayHeaders['content-security-policy'] = @([string]$policy.htmlClasses.$className.enforcementCsp)
        $errorResults = @(Check-Route $route $className $method '404')
        if ($errorResults -match '^FAIL \|' -or -not ($errorResults -match "^PASS \| CSP enforcement $className")) {
            throw "HTML 404 enforcement did not pass: $className $method"
        }
    }
}
$gatewayHeaders['content-security-policy'] = @([string]$policy.htmlClasses.notFound.enforcementCsp)
$gatewayHeaders['location'] = @('/')
$gatewayHeaders['content-type'] = @('application/json')
foreach ($control in @('404 original URL', 'MIME')) {
    if (-not (@(Check-Route '/__edge-contract-probe__/' 'notFound' 'GET' '404') -match "^FAIL \| $control")) {
        throw "Invalid HTML 404 response was accepted: $control"
    }
}
$gatewayHeaders.Remove('location')
$gatewayHeaders['content-type'] = @('text/html; charset=utf-8')
$script:mockResponse.Status = '200'
if (-not (@(Check-Route '/__edge-contract-probe__/' 'notFound' 'HEAD' '404') -match '^FAIL \| HTTPS response')) {
    throw 'A soft 404 was accepted.'
}
$gatewayHeaders['content-security-policy'] = @([string]$policy.htmlClasses.notificationGateway.enforcementCsp)
$gatewayHeaders.Remove('cache-control')
if (-not (@(Check-Route '/notificacoes/' 'notificationGateway' 'GET') -match '^PENDENTE \| Cache-Control')) {
    throw 'Missing Cache-Control must remain pending.'
}
if ((@($rows) -join "`n").Contains($policy.htmlClasses.notificationGateway.enforcementCsp)) {
    throw 'Raw CSP leaked into sanitized evidence.'
}

# Exercise the executable's policy gate with isolated JSON fixtures; never send requests.
$fixtureRoot = Join-Path $testRoot 'fixture'
$fixtureScripts = Join-Path $fixtureRoot '.github/scripts'
New-Item -ItemType Directory -Path $fixtureScripts -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'homologate-domain-edge.ps1') -Destination $fixtureScripts
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'print-security-edge-rules.cjs') -Destination $fixtureScripts
$fixturePolicy = Join-Path $fixtureRoot '.github/security-edge-policy.json'
$fixtureScript = Join-Path $fixtureScripts 'homologate-domain-edge.ps1'
$sourcePolicy = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../security-edge-policy.json') -Raw
function Assert-PolicyFixture([string]$name, [scriptblock]$change, [bool]$shouldPass, [string]$expectedError = '') {
    $copy = $sourcePolicy | ConvertFrom-Json
    & $change $copy
    $copy | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $fixturePolicy -Encoding UTF8
    $fixtureReport = Join-Path $testRoot "$name-report.txt"
    $oldPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = @(& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fixtureScript -NoNetwork -ReportPath $fixtureReport 2>&1) -join "`n"
        $exitCode = $LASTEXITCODE
    } finally { $ErrorActionPreference = $oldPreference }
    if (($exitCode -eq 0) -ne $shouldPass) { throw "Policy fixture result changed: $name" }
    if (-not $shouldPass -and ($output -notmatch [regex]::Escape($expectedError) -or $output -match 'unreviewedClassSecret')) {
        throw "Policy fixture error changed or exposed input: $name"
    }
}
Assert-PolicyFixture 'valid-six' {} $true
Assert-PolicyFixture 'stale-azure-class' { param($p) $p.htmlClasses | Add-Member -NotePropertyName 'institutionalWithAzure' -NotePropertyValue $p.htmlClasses.notFound; $p.htmlClasses.PSObject.Properties.Remove('notFound') } $false 'missing=notFound; unexpectedCount=1'
Assert-PolicyFixture 'missing-gateway' { param($p) $p.htmlClasses.PSObject.Properties.Remove('notificationGateway') } $false 'missing=notificationGateway; unexpectedCount=0'
Assert-PolicyFixture 'missing-resume' { param($p) $p.htmlClasses.PSObject.Properties.Remove('resume') } $false 'missing=resume; unexpectedCount=0'
Assert-PolicyFixture 'unknown-additional' { param($p) $p.htmlClasses | Add-Member -NotePropertyName 'unreviewedClassSecret' -NotePropertyValue $p.htmlClasses.resume } $false 'unexpectedCount=1'
Assert-PolicyFixture 'extra-class' { param($p) $p.htmlClasses | Add-Member -NotePropertyName 'extraClass' -NotePropertyValue $p.htmlClasses.resume } $false 'unexpectedCount=1'
Assert-PolicyFixture 'replacement-six' { param($p) $p.htmlClasses.PSObject.Properties.Remove('resume'); $p.htmlClasses | Add-Member -NotePropertyName 'unreviewedClassSecret' -NotePropertyValue $p.htmlClasses.institutional } $false 'missing=resume; unexpectedCount=1'
Assert-PolicyFixture 'reordered' { param($p) $ordered = [ordered]@{}; foreach ($key in @($p.htmlClasses.PSObject.Properties.Name)[-1..-6]) { $ordered[$key] = $p.htmlClasses.$key }; $p.htmlClasses = [pscustomobject]$ordered } $true
Assert-PolicyFixture 'wrong-host' { param($p) $p.targetHost = 'unreviewedClassSecret.example' } $false 'Unexpected policy host.'
$absent = Parse-HeaderBlock "HTTP/1.1 200 OK`r`n" 0
$wildcard = Parse-HeaderBlock "HTTP/1.1 200 OK`r`nAccess-Control-Allow-Origin: *`r`n" 0
$duplicate = Parse-HeaderBlock "HTTP/1.1 200 OK`r`nAccess-Control-Allow-Origin: *`r`nAccess-Control-Allow-Origin: *`r`n" 0
if (-not ((Check-Cors $absent '/biblioteca-offline/' 'GET') -match '^PASS \|') -or
    -not ((Check-Cors $wildcard '/biblioteca-offline/' 'HEAD') -match '^FAIL \|') -or
    -not ((Check-Cors $wildcard '/llms.txt' 'GET') -match '^PASS \|') -or
    -not ((Check-Cors $absent '/llms.txt' 'HEAD') -match '^FAIL \|') -or
    -not ((Check-Cors $duplicate '/llms.txt' 'HEAD') -match '^FAIL \|')) {
    throw 'CORS removal or positive-control regression.'
}
function Request-Headers { return [pscustomobject]@{ ExitCode=28; Status='000'; Headers=@{} } }
$failure = @(Check-Redirect '/' 'http' 'rodrioliveira.com')
if (-not ($failure -match '^FAIL \| Canonical redirect' -and $failure -match '^PENDENTE \| HSTS HTTP scope') -or
    ($failure -match '^PASS \| HSTS HTTP scope')) {
    throw 'A missing HTTP response must never prove the HSTS scope.'
}
Write-Output 'PowerShell edge homologation regressions passed.'
} finally {
    $resolvedTestRoot = (Resolve-Path -LiteralPath $testRoot).Path
    $resolvedTemp = (Resolve-Path -LiteralPath $env:TEMP).Path.TrimEnd('\')
    if (-not $resolvedTestRoot.StartsWith($resolvedTemp + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Unsafe test fixture cleanup path.'
    }
    Remove-Item -LiteralPath $resolvedTestRoot -Recurse -Force
}
