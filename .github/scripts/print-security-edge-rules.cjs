"use strict";
const fs = require("node:fs");
const path = require("node:path");

const policy = JSON.parse(fs.readFileSync(path.join(__dirname, "../security-edge-policy.json"), "utf8"));

function expression(host, paths) {
  if (!/^[a-z0-9.-]+$/.test(host) || !Array.isArray(paths) || !paths.length ||
      paths.some((item) => !/^\/[a-z0-9/.-]*$/.test(item))) {
    throw new Error("Invalid exact host or path in edge policy");
  }
  return `(http.host eq "${host}" and http.request.uri.path in {${paths.map((item) => `"${item}"`).join(" ")}})`;
}

function rules() {
  const entries = Object.entries(policy.htmlClasses).sort((a, b) => a[1].order - b[1].order);
  return entries.map(([name, group]) => ({
    name: `csp-${name}`,
    dashboardName: group.dashboardName,
    order: group.order,
    operation: group.operation,
    expression: expression(policy.targetHost, group.paths),
    // upgrade-insecure-requests has no effect in Report-Only. Keep it for enforcement.
    reportOnlyHeader: "Content-Security-Policy-Report-Only",
    reportOnlyValue: group.reportOnlyCsp.replace(/; upgrade-insecure-requests(?=;|$)/, ""),
    enforcementHeader: "Content-Security-Policy",
    enforcementValue: group.reportOnlyCsp
  }));
}

function inventoryLines(redactAzure = false) {
  const blocks = [];
  const add = (order, ...lines) => blocks.push({ order, lines });
  const baseline = policy.baselineRule;
  add(baseline.order, `${baseline.order}. security-baseline-headers | ${baseline.operation}`,
    `Expression: ${baseline.expression}`, ...Object.entries(baseline.headers).map(([name, value]) => `${name}: ${value}`));
  for (const rule of rules()) {
    const redact = redactAzure && rule.name === "csp-institutionalWithAzure";
    const placeholder = "[copiar o valor literal completo do gerador no SHA publicado]";
    add(rule.order, `${rule.order}. ${rule.dashboardName} | ${rule.operation}`, `Expression: ${rule.expression}`,
      `${rule.reportOnlyHeader}: ${redact ? placeholder : rule.reportOnlyValue}`,
      `${rule.enforcementHeader} (after approval): ${redact ? placeholder : rule.enforcementValue}`);
  }
  const cors = policy.corsHtmlRule;
  add(cors.order, `${cors.order}. cors-html | ${cors.operation} | candidateEnabled=${cors.enabled} | observed=${policy.observedHttp.listedHtmlAcao}; variants=${policy.observedHttp.indexHtmlAcao}`,
    `Expression: ${expression(policy.targetHost, cors.paths)}`, `Header: ${cors.header}`,
    "CORS preserve: JSON, Markdown, feeds, scripts/modules, PDFs, vCards and the Azure backend");
  for (const [name, rule, value] of [
    ["permissions-policy", policy.permissionsPolicyRule, policy.permissionsPolicyRule.value],
    ["hsts-gradual", policy.hsts, policy.hsts.observed]
  ]) {
    add(rule.order, `${rule.order}. ${name} | ${rule.operation} | reportedActive=${rule.reportedActive}`,
      `Expression: ${rule.expression}`, `${rule.header}: ${value}`);
  }
  const discovery = policy.discoveryRule;
  add(discovery.order, `${discovery.order}. ${discovery.name} | ${discovery.operation} | reportedActive=${discovery.reportedActive}`,
    `Expression: ${expression(policy.targetHost, discovery.paths)}`, `${discovery.header}: ${discovery.value}`);
  return [
    `Candidate policy enabled=${policy.enabled}; HTTP observation ${policy.observedHttp.dateUtc}; dashboardVerified=${policy.observedHttp.dashboardVerified}`,
    `Dashboard inventory ${policy.dashboardInventory.activeRules}/${policy.dashboardInventory.quota}; evidence ${policy.dashboardInventory.dateUtc}`,
    ...blocks.sort((a, b) => a.order - b.order).flatMap((block) => block.lines)
  ];
}
if (require.main === module) console.log(inventoryLines().join("\n"));

module.exports = { expression, rules, inventoryLines };
