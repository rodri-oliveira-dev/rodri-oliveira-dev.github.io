"use strict";
const fs = require("node:fs");
const path = require("node:path");

const policy = JSON.parse(fs.readFileSync(path.join(__dirname, "../security-edge-policy.json"), "utf8"));
const htmlResponse = 'http.response.code eq 200 and http.response.content_type.media_type eq "text/html"';

function expression(host, paths, pathPrefixes = []) {
  if (!/^[a-z0-9.-]+$/.test(host)) throw new Error("Invalid host in edge policy");
  return `(http.host eq "${host}" and ${pathScope(paths, pathPrefixes)})`;
}

function pathScope(paths, pathPrefixes = []) {
  if (!Array.isArray(paths) || !paths.length ||
      paths.some((item) => !/^\/[a-z0-9/.-]*$/.test(item)) || !Array.isArray(pathPrefixes) ||
      pathPrefixes.some((item) => !/^\/[a-z0-9/.-]+\/$/.test(item))) {
    throw new Error("Invalid exact path or path prefix in edge policy");
  }
  const exact = `http.request.uri.path in {${paths.map((item) => `"${item}"`).join(" ")}}`;
  const prefixes = pathPrefixes.map((prefix) => `starts_with(http.request.uri.path, "${prefix}")`);
  return prefixes.length ? `(${[exact, ...prefixes].join(" or ")})` : exact;
}

function htmlPaths(group) {
  return [...group.paths, ...indexAliases(group)];
}

function indexAliases(group) {
  return group.paths.filter((route) => route.endsWith("/")).map((route) => `${route}index.html`);
}

function cspExpression(host, group) {
  const currentScope = pathScope(group.paths, group.pathPrefixes);
  const aliases = indexAliases(group);
  if (!aliases.length) return `(http.host eq "${host}" and ${currentScope})`;
  return `(http.host eq "${host}" and (${currentScope} or (${htmlResponse} and ${pathScope(aliases)})))`;
}

function corsExpression() {
  const documents = Object.entries(policy.htmlClasses).filter(([name]) => name !== "notFound").map(([, group]) => group);
  const htmlScope = pathScope(documents.flatMap(htmlPaths), documents.flatMap((group) => group.pathPrefixes ?? []));
  const legacyScope = pathScope(policy.corsHtmlRule.legacyRestrictedPaths);
  return `(http.host eq "${policy.targetHost}" and ((${htmlResponse} and ${htmlScope}) or ${legacyScope}))`;
}

function matchesHtmlGroup(group, route, status, mediaType) {
  return status === 200 && mediaType === "text/html" &&
    (htmlPaths(group).includes(route) || (group.pathPrefixes ?? []).some((prefix) => route.startsWith(prefix)));
}

function matchesCspGroup(group, route, status, mediaType) {
  if (group.responseStatus) {
    return mediaType === group.mediaType && !route.startsWith("/api/") &&
      (status === group.responseStatus || group.paths.includes(route));
  }
  return group.paths.includes(route) || (group.pathPrefixes ?? []).some((prefix) => route.startsWith(prefix)) ||
    (status === 200 && mediaType === "text/html" && indexAliases(group).includes(route));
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
      cspExpression(policy.targetHost, group),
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
  add(cors.order, `${cors.order}. cors-html | ${cors.operation} | candidateEnabled=${cors.enabled}`,
    `Expression: ${corsExpression()}`, `Header: ${cors.header}`,
    "CORS preserve: JSON, Markdown, feeds, scripts/modules, PDFs, vCards and APIs, with explicit legacy paths for the manifest, service worker and retired PT-BR catalog");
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

module.exports = { expression, rules, inventoryLines, htmlPaths, matchesHtmlGroup, matchesCspGroup, corsExpression };
