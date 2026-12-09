#!/usr/bin/env bash
# Keep SDK selection fail-closed; stdout is the exact stable version for provenance.
set -euo pipefail

case "${1:-}" in
  version)
    sdk="$(DOTNET_NOLOGO=1 dotnet --version)"
    if [[ ! "$sdk" =~ ^10\.0\.[0-9]+$ ]]; then
      printf '::error::Expected stable .NET 10.0 SDK; selected %q\n' "$sdk" >&2
      exit 1
    fi
    printf 'Selected .NET SDK: %s\n' "$sdk" >&2
    printf '%s\n' "$sdk"
    ;;
  prepare-legacy)
    # An older published SHA can lack the policy. Never overwrite its tracked files.
    if [[ ! -e global.json && ! -L global.json ]]; then
      test -f "${2:?Missing authorized SDK policy}"
      cp -- "$2" global.json
    fi
    test -f global.json && test ! -L global.json
    ;;
  *)
    echo 'Expected version or prepare-legacy' >&2
    exit 2
    ;;
esac
