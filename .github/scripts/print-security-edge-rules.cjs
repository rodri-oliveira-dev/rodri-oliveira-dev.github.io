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

if (require.main === module) {
  console.log(`Candidate policy enabled=${policy.enabled}; HTTP observation ${policy.observedHttp.dateUtc}; dashboardVerified=${policy.observedHttp.dashboardVerified}`);
  console.log(`${policy.baselineRule.order}. security-baseline-headers | ${policy.baselineRule.operation}`);
  console.log(`Expression: ${policy.baselineRule.expression}`);
  for (const [name, value] of Object.entries(policy.baselineRule.headers)) console.log(`${name}: ${value}`);
  for (const rule of rules()) {
    console.log(`${rule.order}. ${rule.name} | ${rule.operation}`);
    console.log(`Expression: ${rule.expression}`);
    console.log(`${rule.reportOnlyHeader}: ${rule.reportOnlyValue}`);
    console.log(`${rule.enforcementHeader} (after approval): ${rule.enforcementValue}`);
  }
  const htmlPaths = Object.values(policy.htmlClasses).flatMap((group) => group.paths);
  console.log(`${policy.corsHtmlRule.order}. cors-html | ${policy.corsHtmlRule.operation} | candidateEnabled=${policy.corsHtmlRule.enabled} | observed=${policy.observedHttp.listedHtmlAcao}; variants=${policy.observedHttp.indexHtmlAcao}`);
  console.log(`Expression: ${expression(policy.targetHost, htmlPaths)}`);
  console.log(`Header: ${policy.corsHtmlRule.header}`);
  const indexVariants = htmlPaths.filter((route) => route.endsWith("/")).map((route) => `${route}index.html`);
  console.log(`CORS index.html variants (27; pending consumer review and approval): ${expression(policy.targetHost, indexVariants)}`);
  console.log(`${policy.permissionsPolicyRule.order}. permissions-policy | ${policy.permissionsPolicyRule.operation} | reportedActive=${policy.permissionsPolicyRule.reportedActive}`);
  console.log(`Expression: ${policy.permissionsPolicyRule.expression}`);
  console.log(`${policy.permissionsPolicyRule.header}: ${policy.permissionsPolicyRule.value}`);
  console.log(`${policy.hsts.order}. hsts-gradual | ${policy.hsts.operation} | reportedActive=${policy.hsts.reportedActive}`);
  console.log(`Expression: ${policy.hsts.expression}`);
  console.log(`${policy.hsts.header}: ${policy.hsts.observed}`);
}

module.exports = { expression, rules };
