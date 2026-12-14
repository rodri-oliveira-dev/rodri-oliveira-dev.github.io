"use strict";
const fs = require("node:fs");
const path = require("node:path");

const policy = JSON.parse(fs.readFileSync(path.join(__dirname, "../security-edge-policy.json"), "utf8"));

function expression(host, paths, pathPrefixes = []) {
  if (!/^[a-z0-9.-]+$/.test(host) || !Array.isArray(paths) || !paths.length ||
      paths.some((item) => !/^\/[a-z0-9/.-]*$/.test(item)) || !Array.isArray(pathPrefixes) ||
      pathPrefixes.some((item) => !/^\/[a-z0-9/.-]+\/$/.test(item))) {
    throw new Error("Invalid host, exact path or path prefix in edge policy");
  }
  const exact = `http.request.uri.path in {${paths.map((item) => `"${item}"`).join(" ")}}`;
  const prefixes = pathPrefixes.map((prefix) => `starts_with(http.request.uri.path, "${prefix}")`);
  const scope = prefixes.length ? `(${[exact, ...prefixes].join(" or ")})` : exact;
  return `(http.host eq "${host}" and ${scope})`;
}

function notFoundExpression(host, group) {
  if (host !== "rodrioliveira.com" || group.responseStatus !== 404 || group.mediaType !== "text/html" ||
      !Array.isArray(group.paths) || group.paths.length !== 1 || group.paths[0] !== "/404.html") {
    throw new Error("Invalid HTML 404 scope in edge policy");
  }
  return `(http.host eq "${host}" and ssl and not starts_with(http.request.uri.path, "/api/")` +
    ' and not cf.response.error_type in {"managed_challenge" "iuam" "legacy_challenge" "country_challenge" "precursor_interstitial"}' +
    ` and http.response.content_type.media_type eq "${group.mediaType}"` +
    ` and (http.response.code eq ${group.responseStatus} or http.request.uri.path eq "${group.paths[0]}"))`;
}

function rules() {
  const entries = Object.entries(policy.htmlClasses).sort((a, b) => a[1].order - b[1].order);
  return entries.map(([name, group]) => ({
    name: `csp-${name}`,
    dashboardName: group.dashboardName,
    order: group.order,
    operation: group.operation,
    expression: name === "notFound" ? notFoundExpression(policy.targetHost, group) :
      expression(policy.targetHost, group.paths, group.pathPrefixes),
    // upgrade-insecure-requests has no effect in Report-Only. Keep it for enforcement.
    reportOnlyHeader: "Content-Security-Policy-Report-Only",
    reportOnlyValue: group.enforcementCsp.replace(/; upgrade-insecure-requests(?=;|$)/, ""),
    enforcementHeader: "Content-Security-Policy",
    enforcementValue: group.enforcementCsp
  }));
}

function inventoryLines() {
  const blocks = [];
  const add = (order, ...lines) => blocks.push({ order, lines });
  const baseline = policy.baselineRule;
  add(baseline.order, `${baseline.order}. security-baseline-headers | ${baseline.operation}`,
    `Expression: ${baseline.expression}`, ...Object.entries(baseline.headers).map(([name, value]) => `${name}: ${value}`));
  for (const rule of rules()) {
    add(rule.order, `${rule.order}. ${rule.dashboardName} | ${rule.operation}`, `Expression: ${rule.expression}`,
      `${rule.enforcementHeader}: ${rule.enforcementValue}`,
      `${rule.reportOnlyHeader} (rollback reference): ${rule.reportOnlyValue}`);
  }
  const cors = policy.corsHtmlRule;
  add(cors.order, `${cors.order}. cors-html | ${cors.operation} | candidateEnabled=${cors.enabled} | observed=${policy.observedHttp.listedHtmlAcao}; variants=${policy.observedHttp.indexHtmlAcao}`,
    `Expression: ${expression(policy.targetHost, cors.paths)}`, `Header: ${cors.header}`,
    "CORS preserve: JSON, Markdown, feeds, scripts/modules, PDFs, vCards and the Azure backend");
  for (const [name, rule, value] of [["hsts-gradual", policy.hsts, policy.hsts.observed]]) {
    add(rule.order, `${rule.order}. ${name} | ${rule.operation} | reportedActive=${rule.reportedActive}`,
      `Expression: ${rule.expression}`, `${rule.header}: ${value}`);
  }
  const discovery = policy.discoveryRule;
  add(discovery.order, `${discovery.order}. ${discovery.name} | ${discovery.operation} | reportedActive=${discovery.reportedActive}`,
    `Expression: ${expression(policy.targetHost, discovery.paths)}`, `${discovery.header}: ${discovery.value}`);
  return [
    `Reference policy enabled=${policy.enabled}; CSP homologation ${policy.cspHomologation.date}; dashboardVerified=${policy.observedHttp.dashboardVerified}`,
    `Reported quota preserved: ${policy.cspHomologation.quotaPreserved}/${policy.dashboardInventory.quota}; historical dashboard inventory: ${policy.dashboardInventory.dateUtc}`,
    ...blocks.sort((a, b) => a.order - b.order).flatMap((block) => block.lines)
  ];
}
if (require.main === module) console.log(inventoryLines().join("\n"));

module.exports = { expression, rules, inventoryLines };
