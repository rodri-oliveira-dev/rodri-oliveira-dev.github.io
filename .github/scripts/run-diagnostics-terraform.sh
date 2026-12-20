#!/usr/bin/env bash
# Executed only inside infra/terraform/diagnostics by the protected reusable jobs.
set -euo pipefail
umask 077
mode="${1:-}"
case "$mode" in plan|plan-seal|apply-reviewed) ;; *) exit 1 ;; esac
scratch="$(mktemp -d "$RUNNER_TEMP/terraform-diagnostics.XXXXXX")"
trap 'rm -rf -- "$scratch"' EXIT
scripts=../../../.github/scripts
report_failure() {
  local status="$1" log="$2"
  if ! python3 "$scripts/terraform-plan-diagnostics.py" "$log" --exit-code "$status" --summary "$GITHUB_STEP_SUMMARY" 2>/dev/null; then
    echo 'Safe diagnostic extraction failed; raw output withheld.' >&2
  fi
  exit "$status"
}
recheck_main() {
  test "$(git rev-parse HEAD)" = "$DIAGNOSTICS_SHA"
  test "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)" = "$DIAGNOSTICS_SHA"
}
recheck_main
if [ "$mode" = plan-seal ]; then
  python3 "$scripts/terraform-plan-custody.py" verify-storage --scope diagnostics
fi
if ! terraform init -backend-config=backend.hcl.example -input=false -lockfile=readonly -no-color >"$scratch/init.log" 2>&1; then
  echo 'Diagnostics backend initialization failed; raw output withheld.' >&2
  exit 1
fi
if [ "$mode" = apply-reviewed ]; then
  python3 "$scripts/terraform-plan-custody.py" restore --scope diagnostics --destination "$scratch/plan.tfplan"
  recheck_main
  status=0
  python3 "$scripts/terraform-plan-custody.py" start-apply --scope diagnostics --plan "$scratch/plan.tfplan" --log "$scratch/apply.log" || status=$?
  if [ "$status" -ne 0 ]; then
    if [ ! -f "$scratch/apply.log" ]; then echo 'Reviewed diagnostic plan validation failed before Terraform Apply started.' >&2; exit 1; fi
    report_failure "$status" "$scratch/apply.log"
  fi
  if [ -f "$scratch/apply.log" ]; then
    echo 'Applied only the private diagnostic plan approved for this run.' >>"$GITHUB_STEP_SUMMARY"
  else
    echo 'Verified the approved diagnostic plan has no pending actions.' >>"$GITHUB_STEP_SUMMARY"
  fi
  exit 0
fi
if [ "$mode" = plan-seal ]; then
  python3 "$scripts/terraform-plan-custody.py" capture-inputs --scope diagnostics --destination "$scratch/plan-inputs.json"
fi
status=0
terraform plan -json -detailed-exitcode -input=false -lock-timeout=5m -no-color -out="$scratch/plan.tfplan" >"$scratch/plan.log" 2>&1 || status=$?
if [ "$status" -ne 0 ] && [ "$status" -ne 2 ]; then
  report_failure "$status" "$scratch/plan.log"
fi
if ! terraform show -json "$scratch/plan.tfplan" >"$scratch/plan.json" 2>"$scratch/show.log"; then
  echo 'Diagnostic plan JSON failed; raw output withheld.' >&2
  exit 1
fi
manifest_args=(--scope diagnostics)
if [ "$TF_VAR_include_function" = true ]; then manifest_args+=(--include-function); fi
python3 "$scripts/terraform-release-plan.py" "$scratch/plan.json" "${manifest_args[@]}"
recheck_main
if [ "$mode" = plan-seal ]; then
  python3 "$scripts/terraform-plan-custody.py" seal --scope diagnostics --plan "$scratch/plan.tfplan" --inputs-before-plan "$scratch/plan-inputs.json"
fi
