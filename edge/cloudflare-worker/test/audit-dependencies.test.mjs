import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { classifyAudit } from "../scripts/audit-dependencies.mjs";

const packages = new Set(["worker-build-tool"]);
const operational = { status: "OPERATIONAL_ERROR", exitCode: 2 };

function report(severity, status) {
  const counts = { info: 0, low: 0, moderate: 0, high: 0, critical: 0, total: 0 };
  const vulnerabilities = {};
  if (severity) {
    counts[severity] = counts.total = 1;
    vulnerabilities["worker-build-tool"] = { severity, via: ["untrusted advisory details"] };
  }
  return { status, stdout: JSON.stringify({
    auditReportVersion: 2, metadata: { vulnerabilities: counts }, vulnerabilities,
  }) };
}

test("passes a clean report and returns only sanitized package data below threshold", () => {
  assert.equal(classifyAudit(report(null, 0), packages).status, "PASS");
  const result = classifyAudit(report("low", 0), packages);
  assert.equal(result.status, "BELOW_THRESHOLD");
  assert.equal(result.exitCode, 0);
  assert.deepEqual(result.findings, [{ name: "worker-build-tool", severity: "low" }]);
});

test("blocks all severities at or above moderate", () => {
  for (const severity of ["moderate", "high", "critical"]) {
    const result = classifyAudit(report(severity, 1), packages);
    assert.equal(result.status, "BLOCKING_VULNERABILITIES");
    assert.equal(result.exitCode, 1);
    assert.equal(result.counts[severity], 1);
  }
});

test("fails closed without exposing registry diagnostics, malformed data or arbitrary identifiers", () => {
  for (const input of [
    { status: 1, stdout: '{"error":{"code":"E503","detail":"synthetic registry secret"}}' },
    { status: 0, stdout: "unparseable synthetic data" },
    { status: 0, stdout: "{}" },
    { status: null, signal: "SIGTERM", error: new Error("synthetic child error") },
    { ...report(null, 0), status: 1 },
    report("moderate", 0),
    { ...report("low", 0), stdout: report("low", 0).stdout.replace('"total":1', '"total":0') },
  ]) {
    assert.deepEqual(classifyAudit(input, packages), operational);
  }
  assert.deepEqual(classifyAudit(report("low", 0), new Set()), operational);
});

test("the CLI includes build tools, forwards blocking results and suppresses raw process output", (t) => {
  const directory = mkdtempSync(join(tmpdir(), "worker-audit-test-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const npm = join(directory, "npm.cjs");
  const cli = fileURLToPath(new URL("../scripts/audit-dependencies.mjs", import.meta.url));
  for (const [child, code, status] of [
    [report(null, 0), 0, "PASS"],
    [{ status: 1, stdout: report("moderate", 1).stdout.replace("worker-build-tool", "wrangler") }, 1, "BLOCKING_VULNERABILITIES"],
    [{ status: 1, stdout: '{"error":{"detail":"synthetic registry secret"}}' }, 2, "OPERATIONAL_ERROR"],
  ]) {
    writeFileSync(npm, `
      const args = process.argv.slice(2);
      if (args[0] !== "audit" || !args.includes("--include=dev") ||
          !args.includes("--audit-level=moderate") || !args.includes("--json")) process.exit(64);
      console.log(${JSON.stringify(child.stdout)});
      console.error("synthetic registry diagnostic");
      process.exitCode = ${child.status};
    `);
    const result = spawnSync(process.execPath, [cli], {
      env: { ...process.env, npm_execpath: npm },
      encoding: "utf8",
    });
    assert.equal(result.status, code);
    assert.ok((result.stdout + result.stderr).includes(status));
    assert.doesNotMatch(result.stdout + result.stderr, /synthetic|untrusted/);
  }
});
