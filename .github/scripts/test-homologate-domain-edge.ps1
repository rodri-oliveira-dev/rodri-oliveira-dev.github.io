# Regression for the read-only report parser. No network calls.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'homologate-domain-edge.ps1') -NoNetwork | Out-Null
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
if ($policy.hsts.observed -cne 'max-age=604800') { throw 'Unexpected HSTS baseline.' }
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
Write-Output 'PowerShell header parser regressions passed.'
