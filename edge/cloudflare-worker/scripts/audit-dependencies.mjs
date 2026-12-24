import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";

const severities = ["info", "low", "moderate", "high", "critical"];
const blocking = new Set(["moderate", "high", "critical"]);
const operational = { status: "OPERATIONAL_ERROR", exitCode: 2 };

export function classifyAudit(result, packages) {
  if (result.error || result.signal || ![0, 1].includes(result.status)) {
    return operational;
  }

  let report;
  try {
    report = JSON.parse(result.stdout);
  } catch {
    return operational;
  }
  const counts = report?.metadata?.vulnerabilities;
  const vulnerabilities = report?.vulnerabilities;
  if (report?.error || report?.auditReportVersion !== 2 || !counts ||
      !vulnerabilities || typeof vulnerabilities !== "object" || Array.isArray(vulnerabilities)) {
    return operational;
  }

  const observed = Object.fromEntries(severities.map((severity) => [severity, 0]));
  const findings = Object.entries(vulnerabilities).sort(([left], [right]) => left.localeCompare(right));
  for (const [name, detail] of findings) {
    // Emit only public npm package identifiers present in the versioned lockfile.
    if (!/^(?:@[a-z0-9_.-]+\/)?[a-z0-9_.-]+$/.test(name) || !packages.has(name) ||
        !severities.includes(detail?.severity)) {
      return operational;
    }
    observed[detail.severity]++;
  }
  if (counts.total !== findings.length || severities.some((severity) => observed[severity] !== counts[severity])) {
    return operational;
  }

  const fails = findings.some(([, detail]) => blocking.has(detail.severity));
  if (result.status !== Number(fails)) return operational;
  return {
    status: fails ? "BLOCKING_VULNERABILITIES" : findings.length ? "BELOW_THRESHOLD" : "PASS",
    exitCode: Number(fails),
    counts: observed,
    findings: findings.map(([name, { severity }]) => ({ name, severity })),
  };
}

export function auditDependencies(npmEntrypoint, cwd, packages) {
  if (!npmEntrypoint) return operational;
  const result = spawnSync(process.execPath, [
    npmEntrypoint, "audit", "--json", "--include=dev", "--audit-level=moderate",
    "--loglevel=silent", "--logs-max=0", "--fetch-retries=1", "--fetch-timeout=20000",
  ], { cwd, encoding: "utf8", timeout: 60000, maxBuffer: 8 * 1024 * 1024 });
  return classifyAudit(result, packages);
}

if (import.meta.main) {
  const cwd = new URL("../", import.meta.url);
  let summary;
  try {
    const lockfile = JSON.parse(readFileSync(new URL("package-lock.json", cwd), "utf8"));
    const packages = new Set(Object.keys(lockfile.packages).map((entry) => entry.split("node_modules/").at(-1)));
    summary = auditDependencies(process.env.npm_execpath, cwd, packages);
  } catch {
    summary = operational;
  }
  if (summary.exitCode === 2) {
    console.error("Worker npm audit: OPERATIONAL_ERROR (npm, registry or invalid audit report)");
  } else {
    console.log(JSON.stringify(summary));
  }
  process.exitCode = summary.exitCode;
}
