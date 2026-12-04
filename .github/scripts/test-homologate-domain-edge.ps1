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
Write-Output 'PowerShell header parser regressions passed.'
