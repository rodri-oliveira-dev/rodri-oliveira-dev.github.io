// Route activation remains gated by operational validation and client migration.
const SITE_ORIGIN = "https://rodrioliveira.com";
const UPSTREAM_ORIGIN = "https://func-portpush-dev-1350159615.azurewebsites.net";
const SITEVERIFY_ORIGIN = "https://challenges.cloudflare.com/turnstile/v0/siteverify";
const UPSTREAM_TIMEOUT_MS = 5000;
const MAX_RESPONSE_BYTES = 4096;
const TURNSTILE_ACTION = "web_push_register";
const REPLAY_WINDOW_MS = 300_000;
const MAX_REPLAY_ENTRIES = 1024;

type Route = { method: "GET" | "POST" | "PATCH" | "DELETE"; path: string; maximumBodyBytes: number };
type RateLimiter = { limit(options: { key: string }): Promise<{ success: boolean }> };
interface Env {
  PORTFOLIO_ANALYTICS?: string;
  PORTFOLIO_ANALYTICS_PWA?: string;
  ENTRA_TENANT_ID: string;
  ENTRA_CLIENT_ID: string;
  ENTRA_CLIENT_SECRET: string;
  ENTRA_SCOPE: string;
  FUNCTION_KEY_CONFIG: string;
  FUNCTION_KEY_REGISTER: string;
  FUNCTION_KEY_REVOKE: string;
  RATE_LIMIT_KEY_SECRET: string;
  TURNSTILE_SECRET: string;
  TURNSTILE_HOSTNAME: string;
  CONFIG_LIMIT: RateLimiter;
  REGISTER_LIMIT: RateLimiter;
  REVOKE_LIMIT: RateLimiter;
}
const ROUTES: readonly Route[] = [
  { method: "GET", path: "/api/web-push/config", maximumBodyBytes: 0 },
  { method: "POST", path: "/api/subscriptions", maximumBodyBytes: 8192 },
  { method: "PATCH", path: "/api/subscriptions", maximumBodyBytes: 512 },
  { method: "DELETE", path: "/api/subscriptions", maximumBodyBytes: 512 },
];

type ErrorCode = "invalid_request" | "forbidden" | "rate_limited" | "temporarily_unavailable";
type Failure = { status: number; code: ErrorCode; retryAfter?: string };
const unavailable: Failure = { status: 503, code: "temporarily_unavailable" };
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
type TokenIdentity = { tenantId: string; clientId: string; clientSecret: string; scope: string };
let cachedToken: { value: string; expiresAt: number; identity: TokenIdentity } | null = null;
let tokenRequest: { identity: TokenIdentity; promise: Promise<string | null> } | null = null;
const redeemedTokens = new Map<string, number>();
let rateKeyMaterial: { secret: string; key: CryptoKey } | null = null;

function tokenIdentity(env: Env): TokenIdentity {
  return { tenantId: env.ENTRA_TENANT_ID, clientId: env.ENTRA_CLIENT_ID,
    clientSecret: env.ENTRA_CLIENT_SECRET, scope: env.ENTRA_SCOPE };
}

function sameIdentity(a: TokenIdentity, b: TokenIdentity): boolean {
  return a.tenantId === b.tenantId && a.clientId === b.clientId &&
    a.clientSecret === b.clientSecret && a.scope === b.scope;
}

async function digest(value: string): Promise<string> {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes), byte => byte.toString(16).padStart(2, "0")).join("");
}

async function rateKey(secret: string, ip: string): Promise<string> {
  let key = rateKeyMaterial?.secret === secret ? rateKeyMaterial.key : null;
  if (!key) {
    key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret),
      { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    rateKeyMaterial = { secret, key };
  }
  const signature = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(ip));
  return Array.from(new Uint8Array(signature), byte => byte.toString(16).padStart(2, "0")).join("");
}

function validConnectingIp(value: string): boolean {
  if (value.length > 45 || !/^[0-9a-fA-F:.]+$/.test(value)) return false;
  if (value.includes(":")) {
    try { return new URL(`http://[${value}]/`).hostname.length > 0; }
    catch { return false; }
  }
  const octets = value.split(".");
  return octets.length === 4 && octets.every(octet => /^\d{1,3}$/.test(octet) && Number(octet) <= 255 &&
    String(Number(octet)) === octet);
}

async function limitRequest(route: Route, request: Request, env: Env): Promise<"allow" | "deny" | "unavailable"> {
  const limiter = route.method === "GET" ? env.CONFIG_LIMIT :
    route.method === "POST" ? env.REGISTER_LIMIT : env.REVOKE_LIMIT;
  if (!limiter || typeof limiter.limit !== "function" ||
      typeof env.RATE_LIMIT_KEY_SECRET !== "string" || env.RATE_LIMIT_KEY_SECRET.length < 32) return "unavailable";
  const candidate = request.headers.get("CF-Connecting-IP");
  const ip = candidate && validConnectingIp(candidate) ? candidate : "unknown";
  try {
    const key = await rateKey(env.RATE_LIMIT_KEY_SECRET, ip);
    const decision = await limiter.limit({ key });
    if (decision?.success === true) return "allow";
    if (decision?.success === false) return "deny";
  } catch { /* A missing or unavailable binding cannot authorize a request. */ }
  return "unavailable";
}

function validTurnstileToken(request: Request): string | null {
  const value = request.headers.get("X-Turnstile-Token");
  return value && value.length <= 2048 && /^[\x21-\x7e]+$/.test(value) ? value : null;
}

async function verifyTurnstile(token: string, env: Env): Promise<"allow" | "deny" | "unavailable"> {
  if (typeof env.TURNSTILE_SECRET !== "string" || env.TURNSTILE_SECRET.length < 20 ||
      typeof env.TURNSTILE_HOSTNAME !== "string" || !/^[a-z0-9.-]{4,253}$/.test(env.TURNSTILE_HOSTNAME)) return "unavailable";
  const fingerprint = await digest(token);
  const now = Date.now();
  const existingExpiry = redeemedTokens.get(fingerprint);
  if (existingExpiry && existingExpiry > now) return "deny";
  if (existingExpiry) redeemedTokens.delete(fingerprint);
  if (redeemedTokens.size >= MAX_REPLAY_ENTRIES) {
    for (const [key, expiresAt] of redeemedTokens) {
      if (expiresAt <= now) redeemedTokens.delete(key);
    }
  }
  if (redeemedTokens.size >= MAX_REPLAY_ENTRIES) return "unavailable";
  redeemedTokens.set(fingerprint, now + REPLAY_WINDOW_MS);
  try {
    const response = await fetch(SITEVERIFY_ORIGIN, {
      method: "POST", redirect: "manual", cache: "no-store", signal: AbortSignal.timeout(2000),
      headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: token }),
    });
    if (response.status !== 200 || !/^application\/json(?:\s*;.*)?$/i.test(response.headers.get("Content-Type") ?? "")) return "unavailable";
    const raw = await boundedText(response.body, 4096);
    if (raw === null) return "unavailable";
    const result: unknown = JSON.parse(raw);
    if (!result || typeof result !== "object" || Array.isArray(result)) return "unavailable";
    const value = result as Record<string, unknown>;
    if (value.success === false && Array.isArray(value["error-codes"]) &&
        value["error-codes"].every(code => typeof code === "string")) {
      const errors = value["error-codes"] as string[];
      if (errors.length !== 1 || !["invalid-input-response", "missing-input-response", "timeout-or-duplicate"].includes(errors[0]))
        return "unavailable";
      redeemedTokens.delete(fingerprint);
      return "deny";
    }
    if (value.success !== true) return "unavailable";
    if (value.hostname !== env.TURNSTILE_HOSTNAME ||
        value.action !== TURNSTILE_ACTION || typeof value.challenge_ts !== "string") return "deny";
    const challengedAt = Date.parse(value.challenge_ts);
    if (!Number.isFinite(challengedAt) || now - challengedAt < -30_000 || now - challengedAt >= REPLAY_WINDOW_MS) return "deny";
    return "allow";
  } catch { return "unavailable"; }
}

function functionKey(route: Route, env: Env): string | null {
  const key = route.method === "GET" ? env.FUNCTION_KEY_CONFIG :
    (route.method === "POST" || route.method === "PATCH") ? env.FUNCTION_KEY_REGISTER : env.FUNCTION_KEY_REVOKE;
  return typeof key === "string" && key.length >= 32 && key.length <= 256 &&
    !/[\s\u0000-\u001f]/.test(key) && key !== "disabled" ? key : null;
}

function validTokenConfiguration(env: Env): boolean {
  return uuid.test(env?.ENTRA_TENANT_ID ?? "") && uuid.test(env?.ENTRA_CLIENT_ID ?? "") &&
    typeof env?.ENTRA_CLIENT_SECRET === "string" && env.ENTRA_CLIENT_SECRET.length >= 20 &&
    typeof env?.ENTRA_SCOPE === "string" && /^api:\/\/[^\s]{8,180}\/\.default$/.test(env.ENTRA_SCOPE);
}

async function acquireToken(env: Env): Promise<string | null> {
  const endpoint = `https://login.microsoftonline.com/${env.ENTRA_TENANT_ID}/oauth2/v2.0/token`;
  const body = new URLSearchParams({
    client_id: env.ENTRA_CLIENT_ID, client_secret: env.ENTRA_CLIENT_SECRET,
    scope: env.ENTRA_SCOPE, grant_type: "client_credentials",
  });
  try {
    const response = await fetch(endpoint, {
      method: "POST", body, redirect: "manual", cache: "no-store",
      headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      signal: AbortSignal.timeout(2000),
    });
    if (response.status !== 200 || !/^application\/json(?:\s*;.*)?$/i.test(response.headers.get("Content-Type") ?? "")) return null;
    const raw = await boundedText(response.body, 10240);
    if (raw === null) return null;
    const data: unknown = JSON.parse(raw);
    if (!data || typeof data !== "object" || Array.isArray(data)) return null;
    const token = data as Record<string, unknown>;
    if (token.token_type !== "Bearer" || typeof token.access_token !== "string" ||
      token.access_token.length < 40 || token.access_token.length > 8192 ||
      !/^[A-Za-z0-9._~-]+$/.test(token.access_token) ||
      typeof token.expires_in !== "number" || !Number.isInteger(token.expires_in) ||
      token.expires_in < 120 || token.expires_in > 86400) return null;
    cachedToken = { value: token.access_token, expiresAt: Date.now() + Math.min(token.expires_in - 60, 3540) * 1000,
      identity: tokenIdentity(env) };
    return token.access_token;
  } catch { return null; }
}

async function serviceToken(env: Env): Promise<string | null> {
  const identity = tokenIdentity(env);
  if (cachedToken && cachedToken.expiresAt > Date.now() &&
      sameIdentity(cachedToken.identity, identity)) return cachedToken.value;
  if (tokenRequest && sameIdentity(tokenRequest.identity, identity)) return tokenRequest.promise;
  const promise = acquireToken(env).finally(() => {
    if (tokenRequest?.promise === promise) tokenRequest = null;
  });
  tokenRequest = { identity, promise };
  return promise;
}

function headers(correlationId: string, origin: string | null): Headers {
  const result = new Headers({
    "Cache-Control": "no-store",
    "Content-Type": "application/json; charset=utf-8",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Correlation-Id": correlationId,
  });
  if (origin === SITE_ORIGIN) {
    result.set("Access-Control-Allow-Origin", SITE_ORIGIN);
    result.set("Vary", "Origin");
  }
  return result;
}

function fail(failure: Failure, id: string, origin: string | null, extra?: Record<string, string>): Response {
  const responseHeaders = headers(id, origin);
  if (failure.retryAfter) responseHeaders.set("Retry-After", failure.retryAfter);
  for (const [name, value] of Object.entries(extra ?? {})) responseHeaders.set(name, value);
  return new Response(JSON.stringify({ code: failure.code }), { status: failure.status, headers: responseHeaders });
}

function exactKeys(value: unknown, names: readonly string[]): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value) &&
    Object.keys(value).length === names.length && names.every(name => Object.hasOwn(value, name));
}

const base64Url = /^[A-Za-z0-9_-]+$/;
const subscriptionId = /^sub_[A-Za-z0-9_-]{43}$/;
const capability = /^[A-Za-z0-9_-]{43}$/;
const endpointHosts = new Set([
  "fcm.googleapis.com", "updates.push.services.mozilla.com",
  "push.services.mozilla.com", "web.push.apple.com",
]);

function validEndpoint(value: unknown): boolean {
  if (typeof value !== "string" || value.length > 2048 || value.length === 0) return false;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.port === "" && url.username === "" && url.password === "" &&
      url.hash === "" && url.pathname !== "/" && url.search.length <= 1024 &&
      (endpointHosts.has(url.hostname) ||
        [".notify.windows.com", ".push.apple.com"].some(suffix => url.hostname.endsWith(suffix) && url.hostname.length > suffix.length));
  } catch { return false; }
}

function validBookConsent(value: unknown): boolean {
  return exactKeys(value, ["purposeId", "consentVersion", "privacyNoticeVersion", "internationalTransferConsentGranted", "clickVersion"]) &&
    value.purposeId === "new-book-editions-pt-br" && value.consentVersion === "1.0.0" &&
    value.privacyNoticeVersion === "1.4.0" && value.internationalTransferConsentGranted === true && value.clickVersion === 1;
}

function validInput(method: Route["method"], value: unknown): boolean {
  if (method === "POST") {
    const fields = ["endpoint", "keys", "locale", "purposeId", "consentVersion", "privacyNoticeVersion",
      "consentGranted", "consentMethod", "internationalTransferConsentGranted"];
    if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
    const candidate = value as Record<string, unknown>;
    if ("authorialClickVersion" in candidate) {
      if (candidate.authorialClickVersion !== 1) return false;
      fields.push("authorialClickVersion");
    }
    if ("bookConsent" in candidate) {
      if (!validBookConsent(candidate.bookConsent)) return false;
      fields.push("bookConsent");
    }
    if (!exactKeys(value, fields)) return false;
    if (!exactKeys(value.keys, ["p256Dh", "auth"])) return false;
    const keys = value.keys;
    return validEndpoint(value.endpoint) &&
      typeof keys.p256Dh === "string" && keys.p256Dh.length === 87 && keys.p256Dh.startsWith("B") && base64Url.test(keys.p256Dh) &&
      typeof keys.auth === "string" && keys.auth.length === 22 && base64Url.test(keys.auth) &&
      value.locale === "pt-BR" &&
      (value.purposeId === "new-articles-pt-br" &&
        ((value.consentVersion === "1.3.0" && ["1.3.0", "1.4.0"].some(notice => notice === value.privacyNoticeVersion)) ||
         (value.consentVersion === "1.2.0" && value.privacyNoticeVersion === "1.2.0")) ||
       value.purposeId === "new-book-editions-pt-br" && value.consentVersion === "1.0.0" &&
         value.privacyNoticeVersion === "1.4.0" && validBookConsent(value.bookConsent)) &&
      value.consentGranted === true && value.consentMethod === "explicit-button" &&
      value.internationalTransferConsentGranted === true;
  }
  if (method === "PATCH") {
    const fields = ["subscriptionId", "capability", "action"];
    if (exactKeys(value, [...fields, "bookConsent"])) {
      if (value.action !== "enableBook" || !validBookConsent(value.bookConsent)) return false;
    } else if (exactKeys(value, [...fields, "articleConsentVersion"])) {
      if (value.action !== "enableArticles" || value.articleConsentVersion !== "1.3.0") return false;
    } else if (!exactKeys(value, fields) ||
      !["read", "disableArticles", "disableBook"].some(action => action === value.action)) return false;
    return typeof value.subscriptionId === "string" && subscriptionId.test(value.subscriptionId) &&
      typeof value.capability === "string" && capability.test(value.capability);
  }
  return exactKeys(value, ["subscriptionId", "capability"]) &&
    typeof value.subscriptionId === "string" && subscriptionId.test(value.subscriptionId) &&
    typeof value.capability === "string" && capability.test(value.capability);
}

async function boundedText(stream: ReadableStream<Uint8Array> | null, maximum: number): Promise<string | null> {
  if (!stream) return "";
  const reader = stream.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maximum) { await reader.cancel(); return null; }
      chunks.push(value);
    }
    const bytes = new Uint8Array(total);
    let offset = 0;
    for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch { return null; }
  finally { reader.releaseLock(); }
}

function validUpstreamBody(route: Route, status: number, value: unknown): boolean {
  if (route.method === "GET") return status === 200 &&
    (exactKeys(value, ["enabled"]) && value.enabled === false ||
      exactKeys(value, ["enabled", "vapidPublicKey"]) && value.enabled === true &&
      typeof value.vapidPublicKey === "string" && /^[A-Za-z0-9_-]{87}$/.test(value.vapidPublicKey));
  if (status === 202) return true;
  if (route.method === "PATCH") return status === 200 && exactKeys(value, ["articles", "book"]) &&
    typeof value.articles === "boolean" && typeof value.book === "boolean";
  return route.method === "POST" && status === 201 &&
    exactKeys(value, ["subscriptionId", "cancellationCapability", "recoveryCapability", "expiresAtUtc"]) &&
    typeof value.subscriptionId === "string" && subscriptionId.test(value.subscriptionId) &&
    typeof value.cancellationCapability === "string" && capability.test(value.cancellationCapability) &&
    typeof value.recoveryCapability === "string" && capability.test(value.recoveryCapability) &&
    typeof value.expiresAtUtc === "string" && !Number.isNaN(Date.parse(value.expiresAtUtc));
}

function upstreamFailure(status: number, retryAfter: string | null): Failure {
  if (status === 400 || status === 413 || status === 415) return { status, code: "invalid_request" };
  if (status === 403) return { status, code: "forbidden" };
  if (status === 429) return { status, code: "rate_limited", ...(retryAfter && /^\d{1,3}$/.test(retryAfter) ? { retryAfter } : {}) };
  return unavailable;
}

async function handleRequest(request: Request, env: Env, id: string): Promise<Response> {
    const origin = request.headers.get("Origin");
    let url: URL;
    try { url = new URL(request.url); }
    catch { return fail({ status: 400, code: "invalid_request" }, id, null); }

    if (url.origin !== SITE_ORIGIN || url.username !== "" || url.password !== "" ||
      (origin !== null && origin !== SITE_ORIGIN))
      return fail({ status: 403, code: "forbidden" }, id, null);
    // Check the original spelling where the runtime preserves it. A URL parser
    // may already have collapsed dot segments; fixed route construction below
    // remains the security boundary in that case.
    const rawPath = request.url.match(/^https?:\/\/[^/?#]+(\/[^?#]*)?/)?.[1] ?? "";
    if (request.url.includes("?") || request.url.includes("#") ||
      /[%\\]/.test(rawPath) || /\/\.|\/\//.test(rawPath))
      return fail({ status: 400, code: "invalid_request" }, id, origin);

    const allowed = ROUTES.filter(route => route.path === url.pathname);
    if (allowed.length === 0) return fail({ status: 404, code: "invalid_request" }, id, origin);
    const route = allowed.find(entry => entry.method === request.method);

    if (request.method === "OPTIONS") {
      const wanted = request.headers.get("Access-Control-Request-Method");
      const requestedHeaders = request.headers.get("Access-Control-Request-Headers");
      const permittedHeaders = wanted === "POST" ? "content-type, x-turnstile-token" : "content-type";
      const askedHeaders = requestedHeaders?.toLowerCase().split(",").map(value => value.trim()) ?? [];
      if (origin !== SITE_ORIGIN || !allowed.some(entry => entry.method === wanted) ||
        askedHeaders.some(value => !permittedHeaders.split(", ").includes(value)))
        return fail({ status: 403, code: "forbidden" }, id, origin);
      const responseHeaders = headers(id, origin);
      responseHeaders.delete("Content-Type");
      responseHeaders.set("Access-Control-Allow-Methods", allowed.map(entry => entry.method).join(", "));
      responseHeaders.set("Access-Control-Allow-Headers", wanted === "POST" ? "Content-Type, X-Turnstile-Token" : "Content-Type");
      responseHeaders.set("Access-Control-Max-Age", "0");
      return new Response(null, { status: 204, headers: responseHeaders });
    }
    if (!route) return fail({ status: 405, code: "invalid_request" }, id, origin,
      { Allow: allowed.map(entry => entry.method).join(", ") });

    let body: string | undefined;
    if (route.maximumBodyBytes > 0) {
      if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(request.headers.get("Content-Type") ?? ""))
        return fail({ status: 415, code: "invalid_request" }, id, origin);
      if (request.headers.has("Content-Encoding")) return fail({ status: 415, code: "invalid_request" }, id, origin);
      const length = request.headers.get("Content-Length");
      if (length !== null && (!/^\d+$/.test(length) || Number(length) > route.maximumBodyBytes))
        return fail({ status: 413, code: "invalid_request" }, id, origin);
      const input = await boundedText(request.body, route.maximumBodyBytes);
      if (input === null) return fail({ status: 413, code: "invalid_request" }, id, origin);
      try { if (!validInput(route.method, JSON.parse(input))) throw new Error(); }
      catch { return fail({ status: 400, code: "invalid_request" }, id, origin); }
      body = input;
    } else if (request.body !== null || request.headers.has("Content-Length") || request.headers.has("Content-Type")) {
      return fail({ status: 400, code: "invalid_request" }, id, origin);
    }

    if (!validTokenConfiguration(env)) return fail(unavailable, id, origin);
    const key = functionKey(route, env);
    if (!key) return fail(unavailable, id, origin);
    const limited = await limitRequest(route, request, env);
    if (limited === "deny") return fail({ status: 429, code: "rate_limited", retryAfter: "60" }, id, origin);
    if (limited === "unavailable") return fail(unavailable, id, origin);
    if (route.method === "POST") {
      const challenge = validTurnstileToken(request);
      if (!challenge) return fail({ status: 403, code: "forbidden" }, id, origin);
      const verified = await verifyTurnstile(challenge, env);
      if (verified === "deny") return fail({ status: 403, code: "forbidden" }, id, origin);
      if (verified === "unavailable") return fail(unavailable, id, origin);
    }

    const token = await serviceToken(env);
    if (!token) return fail(unavailable, id, origin);

    const outboundHeaders = new Headers({ Accept: "application/json", "X-Correlation-Id": id,
      Authorization: `Bearer ${token}`, "X-Functions-Key": key });
    if (body !== undefined) outboundHeaders.set("Content-Type", "application/json");
    let upstream: Response;
    try {
      upstream = await fetch(UPSTREAM_ORIGIN + route.path, {
        method: route.method, headers: outboundHeaders, body,
        redirect: "manual", cache: "no-store", signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
      });
    } catch { return fail(unavailable, id, origin); }
    if ([400, 403, 413, 415, 429].includes(upstream.status) || upstream.status >= 500)
      return fail(upstreamFailure(upstream.status, upstream.headers.get("Retry-After")), id, origin);
    if (upstream.status >= 300 && upstream.status < 400) return fail(unavailable, id, origin);
    if (route.method === "GET" ? upstream.status !== 200 :
      route.method === "POST" ? ![201, 202].includes(upstream.status) :
      route.method === "PATCH" ? ![200, 202].includes(upstream.status) : upstream.status !== 202)
      return fail(unavailable, id, origin);
    if (upstream.status === 202) return new Response(null, { status: 202, headers: headers(id, origin) });
    if (!/^application\/json(?:\s*;.*)?$/i.test(upstream.headers.get("Content-Type") ?? ""))
      return fail(unavailable, id, origin);
    const responseText = await boundedText(upstream.body, MAX_RESPONSE_BYTES);
    if (responseText === null) return fail(unavailable, id, origin);
    let data: unknown;
    try { data = JSON.parse(responseText); }
    catch { return fail(unavailable, id, origin); }
    if (!validUpstreamBody(route, upstream.status, data)) return fail(unavailable, id, origin);
    const responseHeaders = headers(id, origin);
    if (route.method === "GET") {
      for (const header of ["X-Web-Push-Authorial-Click", "X-Web-Push-Book-Preferences", "X-Web-Push-Book-Click"]) {
        if (upstream.headers.get(header) === "1") responseHeaders.set(header, "1");
      }
    }
    return new Response(JSON.stringify(data), { status: upstream.status, headers: responseHeaders });
}

// Emit only bounded, server-selected dimensions. Request data, headers, bodies,
// credentials and exception objects must never enter the observability stream.
function recordDecision(request: Request, response: Response, id: string, started: number): void {
  let route = "unmatched";
  try {
    const path = new URL(request.url).pathname;
    if (path === "/api/web-push/config") route = "config";
    else if (path === "/api/subscriptions") route = "subscriptions";
  } catch { /* The route stays unmatched. */ }
  const method = ["GET", "POST", "PATCH", "DELETE", "OPTIONS"].includes(request.method) ? request.method : "OTHER";
  const status = response.status;
  const decision = status < 300 ? "allowed" : status === 429 ? "rate_limited" :
    status === 503 ? "unavailable" : "rejected";
  console.log(JSON.stringify({ event: "edge_api_decision", route, method, status, decision,
    latencyMs: Math.max(0, Math.round(performance.now() - started)), correlationId: id }));
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/api/analytics/state") {
      // No forwarding, cookie processing or application logs for this control.
      const allowed = request.url === SITE_ORIGIN + "/api/analytics/state" && request.method === "GET" &&
        !request.headers.has("Cookie") && !request.headers.has("Authorization") &&
        env.PORTFOLIO_ANALYTICS === "allow-v1";
      return new Response(null, { status: allowed ? 204 : 404, headers: {
        "Cache-Control": "no-store",
        "X-Portfolio-Analytics-Policy": "v1",
        ...(allowed && { "X-Portfolio-Analytics": "portfolio-analytics-v1" }),
        ...(allowed && env.PORTFOLIO_ANALYTICS_PWA === "allow-v1" && { "X-Portfolio-Analytics-PWA": "allow-v1" }),
      } });
    }
    const id = crypto.randomUUID();
    const started = performance.now();
    let response: Response;
    try { response = await handleRequest(request, env, id); }
    catch { response = fail(unavailable, id, null); }
    recordDecision(request, response, id, started);
    return response;
  },
};
