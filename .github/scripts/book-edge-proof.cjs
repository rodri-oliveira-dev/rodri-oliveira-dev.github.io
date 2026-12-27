"use strict";

const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { rules } = require("./print-security-edge-rules.cjs");
const { targetHost } = require("../security-edge-policy.json");

const ORIGIN = "https://" + targetHost;
const BOOK_ROUTES = ["/livros/engenharia-dotnet/", "/en/books/engenharia-dotnet/", "/es/libros/engenharia-dotnet/"];
const APPROVAL = /^([0-9a-f]{64}) (https:\/\/github\.com\/rodri-oliveira-dev\/rodri-oliveira-dev\.github\.io\/issues\/\d+#issuecomment-\d+)$/;

function normalizedCsp(value = "") {
  return value.split(";").map((directive) => directive.trim().replace(/\s+/g, " "))
    .filter(Boolean).sort().join(";");
}

function digest(value) {
  return createHash("sha256").update(value).digest("hex");
}

function policy() {
  const institutional = rules().find((rule) => rule.name === "csp-institutional");
  const fallback = rules().find((rule) => rule.name === "csp-notFound");
  for (const route of BOOK_ROUTES) {
    for (const variant of [route, route + "index.html"]) {
      if (!institutional.expression.includes(JSON.stringify(variant))) throw new Error("Book CSP route missing from edge policy");
    }
  }
  const expected = normalizedCsp(institutional.enforcementValue);
  const worker = readFileSync(path.resolve(__dirname, "../../sw.js"), "utf8");
  if (!worker.includes('const BOOK_EDGE_CSP_SHA256 = "' + digest(expected) + '";')) {
    throw new Error("Book Service Worker CSP differs from the versioned edge policy");
  }
  return { expected, hash: digest(JSON.stringify([institutional, fallback])) };
}

async function verify(evidence, request = fetch) {
  const { expected, hash } = policy();
  const approval = APPROVAL.exec(evidence ?? "");
  if (!approval || approval[1] !== hash) {
    throw new Error("Book edge homologation is missing or stale. Follow the Cloudflare publication runbook.");
  }
  async function probe(route, canonical) {
    const response = await request(ORIGIN + route, {
      method: "HEAD", redirect: "manual", cache: "no-store", signal: AbortSignal.timeout(10000),
    });
    if (response.status === 200 && /^text\/html(?:\s*;|$)/i.test(response.headers.get("content-type") || "") &&
        normalizedCsp(response.headers.get("content-security-policy") || "") === expected) return 200;
    if (canonical && response.status === 404) return 404;
    if (canonical && canonical !== route && [301, 308].includes(response.status)) {
      const location = response.headers.get("location");
      if (location && new URL(location, ORIGIN).href === ORIGIN + canonical) return response.status;
    }
    throw new Error("Book edge CSP probe failed for " + route);
  }
  const [, ...landings] = await Promise.all([
    probe("/"),
    ...BOOK_ROUTES.map((route) => Promise.all([probe(route, route), probe(route + "index.html", route)])),
  ]);
  // An unpublished book is covered by the owner attestation. Once present,
  // each landing and alias must be available in the same observation.
  if (!landings.every(([canonical, alias]) => canonical === 200 && alias !== 404) &&
      !landings.every(([canonical, alias]) => canonical === 404 && alias !== 200)) {
    throw new Error("Book edge probe found a partial publication");
  }
  return approval[2];
}

if (require.main === module) {
  if (process.argv[2] === "--digest") {
    console.log(policy().hash);
  } else {
    verify(process.env.BOOK_EDGE_HOMOLOGATION).then((approval) => {
      console.log("Book edge homologation verified: " + approval);
    }).catch((error) => {
      console.error(error.message);
      process.exitCode = 1;
    });
  }
}

module.exports = { policy, verify };
