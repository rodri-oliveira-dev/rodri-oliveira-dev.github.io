import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { STATES, WebPushLifecycle, validConfig } from "../../assets/js/web-push-lifecycle.mjs";
import { WebPushApiClient, WebPushApiError, WebPushBrowserGateway, WebPushStorage, base64UrlToUint8Array, detectWebPushCapabilities, exactPublicConfiguration } from "../../assets/js/web-push-platform.mjs";
import { WebPushView } from "../../assets/js/web-push-view.mjs";
import { createWebPushBootstrap } from "../../assets/js/web-push-bootstrap.mjs";
import { privacyNoticeUrlForOrigin, WEB_PUSH_CONFIG } from "../../assets/js/web-push-config.mjs";
import { WebPushTurnstile } from "../../assets/js/web-push-turnstile.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const read = (relativePath) => fs.readFileSync(path.join(ROOT, relativePath), "utf8");
const consentFixture = JSON.parse(read(".github/scripts/fixtures/web-push-consent.json"));
const CONFIG = Object.freeze({
  enabled: true,
  locale: "pt-BR",
  purposeId: consentFixture.purposeId,
  consentVersion: consentFixture.consentVersion,
  privacyNoticeVersion: consentFixture.privacyNoticeVersion,
  consentText: consentFixture.consentText,
  privacyNoticeUrl: consentFixture.privacyNoticeUrl,
  apiBaseUrl: "https://api.fixture.invalid/api/",
  turnstileSiteKey: "test-site-key",
  vapidPublicKey: "BCfE1kcD7xO6UF4uXkW7DPPxABEiMZLVmt2t6AUjBshHmM3IYwk6knm8LJg5WXwPBqoJas1Hq4X6j2pQWl2AA0U",
});
const ACTIVE_RECORD = Object.freeze({
  subscriptionId: "sub_" + "A".repeat(43),
  cancellationCapability: "B".repeat(43),
  expiresAtUtc: "2027-11-27T12:00:00Z",
  remoteRevoked: false,
});

const createHarness = ({
  config = CONFIG,
  record = null,
  subscription = null,
  permission = "default",
  supported = true,
  installRequired = false,
  registerResponse,
  revokeResponses = [{ status: 202 }],
  unsubscribeResults = [true],
  now = Date.parse("2026-11-27T12:00:00Z"),
  challengeToken = "synthetic-token",
  authorialClickVersion = null,
  bookClickVersion = null,
  editorialPreferences = { articles: true, book: false },
  waitForPreference,
} = {}) => {
  const calls = { permission: 0, subscribe: 0, unsubscribe: 0, register: 0, revoke: 0, waits: [], writes: [], clears: 0, renders: [], downloads: [] };
  calls.preferences = [];
  calls.preferenceFeedback = [];
  let preferences = { ...editorialPreferences };
  let stored = record;
  let currentSubscription = subscription;
  let actions;
  const browser = {
    getCapabilities: () => ({ supported, installRequired, permission }),
    requestPermission: () => { calls.permission += 1; return Promise.resolve(permission === "denied" ? "denied" : "granted"); },
    getSubscription: async () => currentSubscription,
    subscribe: async () => {
      calls.subscribe += 1;
      currentSubscription = { synthetic: true };
      return currentSubscription;
    },
    getAuthorialClickVersion: async () => authorialClickVersion,
    getBookClickVersion: async () => bookClickVersion,
    unsubscribe: async () => {
      calls.unsubscribe += 1;
      const result = unsubscribeResults[Math.min(calls.unsubscribe - 1, unsubscribeResults.length - 1)];
      if (result instanceof Error) throw result;
      if (result) currentSubscription = null;
      return result;
    },
    serializeSubscription: () => ({ endpoint: "https://push.fixture.invalid/send/synthetic", keys: { p256Dh: "p256-synthetic", auth: "auth-synthetic" } }),
  };
  const api = {
    register: async (payload) => {
      calls.register += 1;
      calls.registrationPayload = payload;
      return registerResponse || { status: 201, data: { ...ACTIVE_RECORD, recoveryCapability: "recover_synthetic_capability" } };
    },
    revoke: async (payload) => {
      calls.revoke += 1;
      calls.revocationPayload = payload;
      const result = revokeResponses[Math.min(calls.revoke - 1, revokeResponses.length - 1)];
      if (result instanceof Error) throw result;
      return result;
    },
    preferences: async (payload) => {
      calls.preferences.push(payload);
      await waitForPreference?.(payload.action);
      if (payload.action === "enableArticles" || payload.action === "disableArticles") {
        preferences.articles = payload.action === "enableArticles";
      } else if (payload.action === "enableBook" || payload.action === "disableBook") {
        preferences.book = payload.action === "enableBook";
      }
      return { ...preferences };
    },
  };
  const storage = {
    read: async () => stored,
    write: async (value) => { stored = structuredClone(value); calls.writes.push(stored); },
    clear: async () => { stored = null; calls.clears += 1; },
  };
  const view = {
    bind: (boundActions) => { actions = boundActions; },
    render: (state, options) => calls.renders.push({ state: structuredClone(state), options }),
    downloadRecovery: (bundle) => calls.downloads.push(structuredClone(bundle)),
    preferenceFeedback: (message) => calls.preferenceFeedback.push(message),
  };
  const lifecycle = new WebPushLifecycle({
    config, browser, api, storage, view,
    challenge: { takeToken: () => challengeToken, reset: () => {} },
    wait: async (delay) => { calls.waits.push(delay); },
    retryDelays: [10, 20],
    now: () => now,
  });
  return { lifecycle, calls, actions: () => actions, getStored: () => stored, setStored: (value) => { stored = value; } };
};

const BOOK_UI_CONFIG = { ...CONFIG, bookPreferencesSupported: true, bookClickEnabled: true };

test("book-only registration requires an explicit choice, transfer consent and the active worker", async () => {
  const compatible = createHarness({ config: BOOK_UI_CONFIG, bookClickVersion: 1 });
  await compatible.lifecycle.initialize();
  await compatible.lifecycle.activate(false, true, false);
  await compatible.lifecycle.activate(false, false, true);
  assert.equal(compatible.calls.permission, 0);
  await compatible.lifecycle.activate(false, true, true);
  assert.equal(compatible.calls.register, 1);
  assert.equal(compatible.calls.registrationPayload.purposeId, "new-book-editions-pt-br");
  assert.equal(compatible.calls.registrationPayload.bookConsent.clickVersion, 1);
  assert.equal(compatible.calls.registrationPayload.bookConsent.internationalTransferConsentGranted, true);
  assert.deepEqual(compatible.calls.renders.at(-1).options.preferences, { articles: false, book: true });

  const incompatible = createHarness({ config: BOOK_UI_CONFIG });
  await incompatible.lifecycle.initialize();
  await incompatible.lifecycle.activate(true, true, true);
  assert.equal(incompatible.calls.register, 0);
  assert.equal(incompatible.getStored(), null);
  assert.equal(incompatible.lifecycle.state.detail, "book-worker-incompatible");

  const older = createHarness({ config: CONFIG });
  await older.lifecycle.initialize();
  await older.lifecycle.activate(true, true, true);
  assert.equal(older.calls.registrationPayload.purposeId, "new-articles-pt-br");
  assert.equal("bookConsent" in older.calls.registrationPayload, false);
});

test("an existing inscription adds the book without accepting articles again and revokes channels independently", async () => {
  const existing = createHarness({
    config: BOOK_UI_CONFIG, record: ACTIVE_RECORD, subscription: { synthetic: true }, bookClickVersion: 1,
  });
  await existing.lifecycle.initialize();
  await existing.lifecycle.preference("enableBook", false);
  assert.equal(existing.calls.preferences.length, 1);
  await existing.lifecycle.preference("enableBook", true);
  const grant = existing.calls.preferences.at(-1);
  assert.equal(grant.capability, ACTIVE_RECORD.cancellationCapability);
  assert.equal(grant.bookConsent.purposeId, "new-book-editions-pt-br");
  assert.equal("articleConsentVersion" in grant, false);
  await existing.lifecycle.preference("disableArticles");
  assert.deepEqual(existing.calls.renders.at(-1).options.preferences, { articles: false, book: true });
  await existing.lifecycle.preference("enableArticles");
  assert.equal(existing.calls.preferences.at(-1).articleConsentVersion, "1.3.0");
  await existing.lifecycle.preference("disableBook");
  assert.deepEqual(existing.calls.renders.at(-1).options.preferences, { articles: true, book: false });
  assert.equal(existing.calls.preferenceFeedback.at(-1), "Preferências salvas.");
  assert.equal(existing.calls.permission, 0);
  assert.equal(existing.calls.subscribe, 0);
  assert.equal(existing.calls.revoke, 0);
});

test("global cancellation waits for the pending preference request without discarding the click", async () => {
  let release;
  const pending = new Promise((resolve) => { release = resolve; });
  const existing = createHarness({
    config: BOOK_UI_CONFIG, record: ACTIVE_RECORD, subscription: { synthetic: true }, bookClickVersion: 1,
    waitForPreference: (action) => action === "enableBook" ? pending : null,
  });
  await existing.lifecycle.initialize();
  const preference = existing.lifecycle.preference("enableBook", true);
  const cancellation = existing.lifecycle.cancel();
  assert.equal(existing.calls.revoke, 0);
  release();
  await Promise.all([preference, cancellation]);
  assert.equal(existing.calls.revoke, 1);
  assert.equal(existing.getStored(), null);
  assert.equal(existing.lifecycle.state.name, STATES.INACTIVE);
});

test("an uncertain preference clears the displayed state and permits a fresh authenticated read", async () => {
  const existing = createHarness({
    config: BOOK_UI_CONFIG, record: ACTIVE_RECORD, subscription: { synthetic: true }, bookClickVersion: 1,
    waitForPreference: (action) => {
      if (action === "enableBook") throw new Error("Synthetic lost response");
    },
  });
  await existing.lifecycle.initialize();
  await existing.lifecycle.preference("enableBook", true);
  assert.equal(existing.calls.renders.at(-1).options.preferences, null);
  assert.match(existing.calls.preferenceFeedback.at(-1), /Não foi possível confirmar/);
  await existing.lifecycle.preference("read");
  assert.deepEqual(existing.calls.renders.at(-1).options.preferences, { articles: true, book: false });
});

test("authorial click capability needs the released API gate and the currently active canonical worker", async () => {
  const origin = "https://rodrioliveira.com";
  const worker = { scriptURL: origin + "/sw.js", postMessage: (_, [port]) => { port.postMessage(1); port.close(); } };
  const registration = { scope: origin + "/", active: worker };
  let expireCapabilityRequest;
  const gateway = new WebPushBrowserGateway({
    windowLike: {
      location: { origin }, MessageChannel,
      setTimeout: (callback) => { expireCapabilityRequest = callback; return 1; },
      clearTimeout: () => { expireCapabilityRequest = undefined; },
    },
    navigatorLike: { serviceWorker: { getRegistration: async () => registration } },
  });
  assert.equal(await gateway.getAuthorialClickVersion(), 1);
  worker.postMessage = () => { throw new Error("worker changed"); };
  assert.equal(await gateway.getAuthorialClickVersion(), null);
  worker.postMessage = (_, [port]) => { registration.active = null; port.postMessage(1); port.close(); };
  assert.equal(await gateway.getAuthorialClickVersion(), null);
  assert.equal(await gateway.getAuthorialClickVersion(), null);
  registration.active = worker;
  const silentWorkerReached = new Promise((resolve) => {
    worker.postMessage = (_, [port]) => { port.close(); resolve(); };
  });
  const unanswered = gateway.getAuthorialClickVersion();
  await silentWorkerReached;
  expireCapabilityRequest();
  assert.equal(await unanswered, null);

  for (const enabled of [true, false]) {
    const client = new WebPushApiClient({
      baseUrl: "https://api.fixture.invalid/api/",
      fetchLike: async () => new Response(JSON.stringify({ enabled: true, vapidPublicKey: CONFIG.vapidPublicKey }),
        { headers: enabled ? { "X-Web-Push-Authorial-Click": "1" } : {} }),
    });
    const remote = await client.getPublicConfiguration();
    assert.equal(remote.authorialClickEnabled, enabled ? true : undefined);
    for (const version of [1, null]) {
      const { lifecycle, calls } = createHarness({ config: { ...CONFIG, ...remote }, authorialClickVersion: version });
      await lifecycle.initialize();
      await lifecycle.activate(true, true);
      assert.equal(calls.registrationPayload?.authorialClickVersion, enabled && version === 1 ? 1 : undefined);
    }
  }
});

test("dedicated notification page owns Web Push controls and each home has one bell link", () => {
  const pt = read("index.html");
  const en = read("en/index.html");
  const es = read("es/index.html");
  const notifications = read("notificacoes/index.html");
  const config = read("assets/js/web-push-config.mjs");
  assert.doesNotMatch(pt, /data-web-push|web-push\.mjs/);
  assert.match(notifications, /data-web-push/);
  assert.match(notifications, /web-push\.mjs/);
  assert.doesNotMatch(en, /data-web-push|web-push\.mjs/);
  assert.doesNotMatch(es, /data-web-push|web-push\.mjs/);
  for (const [home, query] of [[pt, ""], [en, "?lang=en"], [es, "?lang=es"]]) {
    assert.equal((home.match(/href="\/notificacoes\/[^"]*"/g) || []).length, 1);
    assert.ok(home.includes(`class="nav-notifications header-control" href="/notificacoes/${query}"`));
  }
  assert.match(notifications, /português brasileiro/);
  assert.match(notifications, /web-push-language\.js/);
  assert.doesNotMatch(notifications, /Quando o novo site estiver disponível/);
  assert.ok(notifications.indexOf("data-web-push-status") < notifications.indexOf("data-web-push-consent-input"));
  assert.ok(notifications.indexOf("data-web-push-consent-input") < notifications.indexOf("data-web-push-activate"));
  assert.ok(notifications.indexOf("data-web-push-cancel") < notifications.indexOf("data-web-push-recovery-disclosure"));
  assert.match(notifications, /<details class="web-push-recovery-disclosure"/);
  assert.match(config, /enabled: false/);
  assert.match(config, /apiBaseUrl: "\/api\/"/);
  assert.equal(WEB_PUSH_CONFIG.turnstileSiteKey, "0x4AAAAAAGpSUH8hMway6tOe");
  assert.match(WEB_PUSH_CONFIG.turnstileSiteKey, /^0x4[A-Za-z0-9_-]+$/);
  assert.doesNotMatch(WEB_PUSH_CONFIG.turnstileSiteKey, /^[123]x/);
  assert.notEqual(WEB_PUSH_CONFIG.turnstileSiteKey, CONFIG.turnstileSiteKey);
  assert.match(config, /vapidPublicKey: null/);
  assert.match(config, /privacyNoticeVersion: "1\.3\.0"/);
  const privacy = read("privacidade-web-push/index.html");
  assert.match(config, /privacyNoticeUrl: privacyNoticeUrlForOrigin\(globalThis\.location\?\.origin\)/);
  assert.match(notifications, /href="\/privacidade-web-push\/" data-web-push-privacy/);
  assert.doesNotMatch(pt, /web-push-privacy-section|atualizada em 01\/12\/2026/);
  assert.match(privacy, /Versão 1\.4\.0 · atualizada em 28\/12\/2026/);
  assert.match(privacy, /Os avisos de novas edições oficiais de Engenharia \.NET/);
  assert.match(notifications, /data-web-push-transfer-consent-input/);
  assert.match(privacy, /<h1 id="web-push-privacy-title">/);
  assert.match(privacy, /Notificações opcionais/);
  assert.match(privacy, /A disponibilidade e o gerenciamento de inscrições/);
  assert.doesNotMatch(privacy, /As notificações ainda estão desativadas/);
  assert.doesNotMatch(privacy, /data-web-push-consent|web-push\.mjs/);
  assert.doesNotMatch(notifications, new RegExp(consentFixture.consentText.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
});

test("privacy notice follows only the reviewed site origins", () => {
  const domain = JSON.parse(read(".github/site-domain.json"));
  assert.equal(privacyNoticeUrlForOrigin(domain.legacyOrigin), domain.legacyOrigin + "/privacidade-web-push/");
  assert.equal(privacyNoticeUrlForOrigin(domain.migrationTargetOrigin), domain.migrationTargetOrigin + "/privacidade-web-push/");
  for (const value of ["https://www.rodrioliveira.com", "https://rodrioliveira.com.evil.test", "http://rodrioliveira.com"]) {
    assert.equal(privacyNoticeUrlForOrigin(value), null);
  }
});

test("disabled public gate never inspects browser, storage, permission or API", async () => {
  const disabled = createHarness({ config: { ...CONFIG, enabled: false } });
  disabled.lifecycle.browser.getCapabilities = () => { throw new Error("must not inspect browser"); };
  await disabled.lifecycle.initialize();
  await disabled.lifecycle.activate(true);
  assert.equal(disabled.lifecycle.state.name, STATES.DISABLED);
  assert.equal(disabled.calls.permission, 0);
  assert.equal(disabled.calls.subscribe, 0);
  assert.equal(disabled.calls.register, 0);
});

test("capability detection covers iOS installation, Android and desktop contexts", () => {
  const Notification = { permission: "default" };
  const baseWindow = { isSecureContext: true, Notification, PushManager: class {}, matchMedia: () => ({ matches: false }) };
  const ios = { serviceWorker: {}, platform: "MacIntel", maxTouchPoints: 5, userAgent: "Synthetic browser" };
  assert.deepEqual(detectWebPushCapabilities({ windowLike: baseWindow, navigatorLike: ios }), {
    supported: false, installRequired: true, permission: "default",
  });
  assert.equal(detectWebPushCapabilities({
    windowLike: { ...baseWindow, matchMedia: () => ({ matches: true }) }, navigatorLike: ios,
  }).supported, true);
  for (const navigatorLike of [
    { serviceWorker: {}, platform: "Linux armv8l", maxTouchPoints: 5, userAgent: "Synthetic Android" },
    { serviceWorker: {}, platform: "Win32", maxTouchPoints: 0, userAgent: "Synthetic desktop" },
    { serviceWorker: {}, platform: "MacIntel", maxTouchPoints: 0, userAgent: "Synthetic desktop Safari" },
  ]) {
    assert.deepEqual(detectWebPushCapabilities({ windowLike: baseWindow, navigatorLike }), {
      supported: true, installRequired: false, permission: "default",
    });
  }
  assert.equal(detectWebPushCapabilities({
    windowLike: { ...baseWindow, isSecureContext: false }, navigatorLike: { serviceWorker: {}, platform: "Linux", maxTouchPoints: 0 },
  }).supported, false);
});

test("initialization reports install, unsupported and denied states without prompting", async () => {
  for (const [options, expected] of [
    [{ installRequired: true }, STATES.INSTALL_REQUIRED],
    [{ supported: false }, STATES.UNSUPPORTED],
    [{ permission: "denied" }, STATES.PERMISSION_DENIED],
  ]) {
    const harness = createHarness(options);
    await harness.lifecycle.initialize();
    assert.equal(harness.lifecycle.state.name, expected);
    assert.equal(harness.calls.permission, 0);
    assert.equal(harness.calls.subscribe, 0);
  }
});

test("permission granted without an inscription remains inactive and does not request permission", async () => {
  const harness = createHarness({ permission: "granted" });
  await harness.lifecycle.initialize();
  assert.deepEqual(harness.lifecycle.state, { name: STATES.INACTIVE, detail: { permission: "granted" } });
  assert.equal(harness.calls.permission, 0);
  assert.equal(harness.calls.register, 0);
});

test("missing Turnstile sitekey blocks new registration but preserves cancellation and recovery", async () => {
  const config = { ...CONFIG, turnstileSiteKey: null };
  assert.equal(validConfig(config), false);
  const existing = createHarness({ config, record: ACTIVE_RECORD, subscription: { synthetic: true } });
  await existing.lifecycle.initialize();
  assert.equal(existing.lifecycle.state.name, STATES.ACTIVE);
  await existing.lifecycle.cancel();
  assert.equal(existing.calls.revoke, 1);
  assert.equal(existing.calls.register, 0);

  const recovery = createHarness({ config, subscription: { synthetic: true } });
  await recovery.lifecycle.initialize();
  assert.equal(recovery.lifecycle.state.name, STATES.RECOVERY_REQUIRED);
  await recovery.lifecycle.recoverAndCancel({ subscriptionId: ACTIVE_RECORD.subscriptionId,
    recoveryCapability: "C".repeat(43) });
  assert.equal(recovery.calls.revoke, 1);
  assert.equal(recovery.calls.register, 0);

  const fresh = createHarness({ config });
  await fresh.lifecycle.initialize();
  await fresh.lifecycle.activate(true, true);
  assert.equal(fresh.calls.permission, 0);
  assert.equal(fresh.calls.register, 0);
});

test("activation requires affirmative consent and requests permission only from the action", async () => {
  const harness = createHarness();
  await harness.lifecycle.initialize();
  await harness.lifecycle.activate(false);
  await harness.lifecycle.activate(true, false);
  assert.equal(harness.calls.permission, 0);
  assert.equal(harness.calls.subscribe, 0);
  await harness.actions().activate(true, true);
  assert.equal(harness.lifecycle.state.name, STATES.ACTIVE);
  assert.equal(harness.calls.permission, 1);
  assert.equal(harness.calls.subscribe, 1);
  assert.equal(harness.calls.register, 1);
  assert.equal(harness.calls.registrationPayload.consentVersion, "1.3.0");
  assert.equal(harness.calls.registrationPayload.internationalTransferConsentGranted, true);
  assert.equal(harness.calls.registrationPayload.purposeId, "new-articles-pt-br");
  assert.equal(harness.getStored().cancellationCapability, "B".repeat(43));
  assert.equal("endpoint" in harness.getStored(), false);
  assert.equal("recoveryCapability" in harness.getStored(), false);
  harness.actions().exportRecovery();
  assert.deepEqual(harness.calls.downloads, [{ subscriptionId: "sub_" + "A".repeat(43), recoveryCapability: "recover_synthetic_capability" }]);
});

test("native permission failure is recoverable and never reaches subscribe", async () => {
  const harness = createHarness();
  harness.lifecycle.browser.requestPermission = () => {
    harness.calls.permission += 1;
    return Promise.reject(new Error("synthetic permission failure"));
  };
  await harness.lifecycle.initialize();
  await harness.lifecycle.activate(true, true);
  assert.equal(harness.lifecycle.state.name, STATES.ERROR);
  assert.equal(harness.calls.permission, 1);
  assert.equal(harness.calls.subscribe, 0);
});

test("registration conflict or uncertain failure never retries or automatically resubscribes", async () => {
  const conflict = createHarness({ registerResponse: { status: 202, data: null } });
  await conflict.lifecycle.initialize();
  await conflict.lifecycle.activate(true, true);
  assert.equal(conflict.lifecycle.state.name, STATES.RECOVERY_REQUIRED);
  assert.equal(conflict.calls.register, 1);
  assert.equal(conflict.calls.unsubscribe, 1);
  assert.equal(conflict.calls.subscribe, 1);

  const failure = createHarness({ registerResponse: new Error("synthetic") });
  failure.lifecycle.api.register = async () => { failure.calls.register += 1; throw new Error("synthetic"); };
  await failure.lifecycle.initialize();
  await failure.lifecycle.activate(true, true);
  assert.equal(failure.lifecycle.state.name, STATES.ERROR);
  await failure.lifecycle.initialize();
  assert.equal(failure.calls.subscribe, 1);
  assert.equal(failure.calls.register, 1);
});

test("remote cancellation is retried idempotently before local unsubscribe", async () => {
  const harness = createHarness({
    record: ACTIVE_RECORD,
    subscription: { synthetic: true },
    revokeResponses: [new Error("offline"), { status: 503 }, { status: 202 }],
  });
  await harness.lifecycle.initialize();
  await harness.lifecycle.cancel();
  assert.equal(harness.lifecycle.state.name, STATES.INACTIVE);
  assert.deepEqual(harness.lifecycle.state.detail, { canceled: true });
  assert.equal(harness.calls.revoke, 3);
  assert.deepEqual(harness.calls.waits, [10, 20]);
  assert.equal(harness.calls.unsubscribe, 1);
  assert.equal(harness.calls.clears, 1);
  assert.deepEqual(harness.calls.revocationPayload, {
    subscriptionId: ACTIVE_RECORD.subscriptionId,
    capability: ACTIVE_RECORD.cancellationCapability,
  });
});

test("backend failure preserves capability and never performs local unsubscribe", async () => {
  const harness = createHarness({
    record: ACTIVE_RECORD,
    subscription: { synthetic: true },
    revokeResponses: [{ status: 503 }],
  });
  await harness.lifecycle.initialize();
  await harness.lifecycle.cancel();
  assert.equal(harness.lifecycle.state.name, STATES.CANCEL_PENDING_REMOTE);
  assert.notEqual(harness.lifecycle.state.detail?.canceled, true);
  assert.equal(harness.calls.unsubscribe, 0);
  assert.equal(harness.getStored().cancellationCapability, ACTIVE_RECORD.cancellationCapability);
});

test("partial local failure removes cancellation capability only after remote 202 and supports retry", async () => {
  const harness = createHarness({
    record: ACTIVE_RECORD,
    subscription: { synthetic: true },
    unsubscribeResults: [false, true],
  });
  await harness.lifecycle.initialize();
  await harness.lifecycle.cancel();
  assert.equal(harness.lifecycle.state.name, STATES.CANCEL_PENDING_LOCAL);
  assert.equal(harness.getStored().remoteRevoked, true);
  assert.equal("cancellationCapability" in harness.getStored(), false);
  await harness.lifecycle.retry();
  assert.equal(harness.lifecycle.state.name, STATES.INACTIVE);
  assert.equal(harness.calls.revoke, 1);
  assert.equal(harness.calls.unsubscribe, 2);
});

test("repeated local cleanup failure remains retryable", async () => {
  const harness = createHarness({
    record: ACTIVE_RECORD,
    subscription: { synthetic: true },
    unsubscribeResults: [false, false],
  });
  await harness.lifecycle.initialize();
  await harness.lifecycle.cancel();
  await harness.lifecycle.retry();
  assert.equal(harness.lifecycle.state.name, STATES.CANCEL_PENDING_LOCAL);
  assert.equal(harness.calls.unsubscribe, 2);
  assert.equal(harness.calls.revoke, 1);
});

test("record loss between initialization and cancellation requests recovery", async () => {
  const harness = createHarness({ record: ACTIVE_RECORD, subscription: { synthetic: true } });
  await harness.lifecycle.initialize();
  harness.setStored(null);
  await harness.lifecycle.cancel();
  assert.equal(harness.lifecycle.state.name, STATES.RECOVERY_REQUIRED);
  assert.equal(harness.calls.revoke, 0);
});

test("concurrent cancellation actions collapse into one lifecycle operation", async () => {
  let release;
  const harness = createHarness({ record: ACTIVE_RECORD, subscription: { synthetic: true } });
  harness.lifecycle.api.revoke = () => {
    harness.calls.revoke += 1;
    return new Promise((resolve) => { release = () => resolve({ status: 202 }); });
  };
  await harness.lifecycle.initialize();
  const first = harness.lifecycle.cancel();
  const second = harness.lifecycle.cancel();
  await new Promise((resolve) => setImmediate(resolve));
  release();
  await Promise.all([first, second]);
  assert.equal(harness.calls.revoke, 1);
  assert.equal(harness.calls.unsubscribe, 1);
});

test("expiration and missing local subscription never trigger renewal", async () => {
  const expired = createHarness({ record: { ...ACTIVE_RECORD, expiresAtUtc: "2025-01-01T00:00:00Z" }, subscription: { synthetic: true } });
  await expired.lifecycle.initialize();
  assert.equal(expired.lifecycle.state.name, STATES.EXPIRED);
  assert.equal(expired.calls.subscribe, 0);

  const missing = createHarness({ record: ACTIVE_RECORD, subscription: null });
  await missing.lifecycle.initialize();
  assert.equal(missing.lifecycle.state.name, STATES.CANCEL_PENDING_REMOTE);
  assert.equal(missing.calls.subscribe, 0);
});

test("bfcache-style reinitialization only reconciles state", async () => {
  const harness = createHarness({ record: ACTIVE_RECORD, subscription: { synthetic: true } });
  await harness.lifecycle.initialize();
  await harness.lifecycle.initialize();
  assert.equal(harness.lifecycle.state.name, STATES.ACTIVE);
  assert.equal(harness.calls.permission, 0);
  assert.equal(harness.calls.subscribe, 0);
  assert.equal(harness.calls.register, 0);
});

test("loss of browser capability preserves remote cancellation without resubscribe", async () => {
  const harness = createHarness({ record: ACTIVE_RECORD, subscription: { synthetic: true }, supported: false });
  await harness.lifecycle.initialize();
  assert.equal(harness.lifecycle.state.name, STATES.CAPABILITY_LOST);
  assert.equal(harness.calls.subscribe, 0);
  await harness.lifecycle.cancel();
  assert.equal(harness.calls.revoke, 1);
  assert.equal(harness.calls.subscribe, 0);
});

test("recovery uses an independent capability in the request body and then cleans locally", async () => {
  const harness = createHarness({ subscription: { synthetic: true } });
  await harness.lifecycle.initialize();
  assert.equal(harness.lifecycle.state.name, STATES.RECOVERY_REQUIRED);
  await harness.lifecycle.recoverAndCancel({ subscriptionId: "sub_" + "R".repeat(43), recoveryCapability: "S".repeat(43) });
  assert.deepEqual(harness.calls.revocationPayload, { subscriptionId: "sub_" + "R".repeat(43), capability: "S".repeat(43) });
  assert.equal(harness.lifecycle.state.name, STATES.INACTIVE);
});

test("recovery remains available without a local record or subscription", async () => {
  const harness = createHarness();
  await harness.lifecycle.initialize();
  assert.equal(harness.lifecycle.state.name, STATES.INACTIVE);
  await harness.lifecycle.recoverAndCancel({ subscriptionId: "sub_" + "T".repeat(43), recoveryCapability: "U".repeat(43) });
  assert.equal(harness.calls.revoke, 1);
  assert.equal(harness.lifecycle.state.name, STATES.INACTIVE);
});

test("API transport keeps capabilities out of URLs and disables credentials, redirects, cache and referrer", async () => {
  const requests = [];
  const client = new WebPushApiClient({
    baseUrl: "https://api.fixture.invalid/api/",
    fetchLike: async (url, options) => { requests.push({ url, options }); return { status: 202, json: async () => null }; },
  });
  await client.revoke({ subscriptionId: "sub_" + "D".repeat(43), capability: "E".repeat(43) });
  assert.equal(requests[0].url, "https://api.fixture.invalid/api/subscriptions");
  assert.doesNotMatch(requests[0].url, /sub_|EEEE/);
  assert.deepEqual({
    credentials: requests[0].options.credentials,
    cache: requests[0].options.cache,
    redirect: requests[0].options.redirect,
    referrerPolicy: requests[0].options.referrerPolicy,
  }, { credentials: "omit", cache: "no-store", redirect: "error", referrerPolicy: "no-referrer" });
  assert.ok(requests[0].options.signal);
  assert.deepEqual(JSON.parse(requests[0].options.body), { subscriptionId: "sub_" + "D".repeat(43), capability: "E".repeat(43) });
  assert.throws(() => new WebPushApiClient({ baseUrl: "http://api.fixture.invalid/api/" }));
});

test("VAPID conversion validates bounded base64url input", () => {
  assert.equal(base64UrlToUint8Array(CONFIG.vapidPublicKey).byteLength, 65);
  assert.throws(() => base64UrlToUint8Array("not-a-key"));
  assert.equal(validConfig(CONFIG), true);
});

test("preference transport uses the existing same-origin resource and validates boolean results", async () => {
  const requests = [];
  let data = { articles: true, book: false };
  const client = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async (url, options) => {
      requests.push({ url, options });
      return { status: 200, json: async () => data };
    },
  });
  const request = { subscriptionId: ACTIVE_RECORD.subscriptionId, capability: ACTIVE_RECORD.cancellationCapability, action: "read" };
  assert.deepEqual(await client.preferences(request), data);
  assert.equal(requests[0].url, CONFIG.apiBaseUrl + "subscriptions");
  assert.equal(requests[0].options.method, "PATCH");
  assert.deepEqual(requests[0].options.headers, { "Content-Type": "application/json" });
  assert.deepEqual(JSON.parse(requests[0].options.body), request);
  data = { articles: true, book: false, extra: true };
  await assert.rejects(client.preferences(request), /Unconfirmed push preferences/);
  data = { articles: true, book: 1 };
  await assert.rejects(client.preferences(request), /Unconfirmed push preferences/);
});

test("frontend implementation contains no logging, subscription route, or VAPID key literals", () => {
  const sources = [
    "assets/js/web-push-bootstrap.mjs", "assets/js/web-push-config.mjs", "assets/js/web-push-lifecycle.mjs",
    "assets/js/web-push-platform.mjs", "assets/js/web-push-view.mjs", "assets/js/web-push-turnstile.mjs", "assets/js/web-push.mjs",
  ].map(read).join("\n");
  assert.doesNotMatch(sources, /console\.|sendBeacon|analytics|telemetry/i);
  assert.doesNotMatch(read("assets/js/web-push-config.mjs"), /api\/subscriptions|[A-Za-z0-9_-]{80,}/);
});

test("public configuration accepts only the exact fail-closed contract", async () => {
  assert.equal(exactPublicConfiguration({ enabled: false }), true);
  assert.equal(exactPublicConfiguration({ enabled: false, vapidPublicKey: CONFIG.vapidPublicKey }), false);
  assert.equal(exactPublicConfiguration({ enabled: true, vapidPublicKey: CONFIG.vapidPublicKey }), true);
  assert.equal(exactPublicConfiguration({ enabled: true, vapidPublicKey: "invalid" }), false);

  const requests = [];
  const client = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async (url, options) => {
      requests.push({ url, options });
      return { status: 200, json: async () => ({ enabled: true, vapidPublicKey: CONFIG.vapidPublicKey }) };
    },
  });
  const result = await client.getPublicConfiguration();
  assert.deepEqual(result, { enabled: true, vapidPublicKey: CONFIG.vapidPublicKey });
  assert.equal(requests[0].url, "https://api.fixture.invalid/api/web-push/config");
  assert.equal(requests[0].options.method, "GET");
  assert.equal(requests[0].options.credentials, "omit");
});

test("API client preserves the browser receiver for injected native dependencies", async () => {
  const calls = [];
  const fetchLike = function (url) {
    assert.equal(this, globalThis);
    calls.push(["fetch", url]);
    return Promise.resolve({ status: 200, json: async () => ({ enabled: false }) });
  };
  const setTimeoutLike = function () {
    assert.equal(this, globalThis);
    calls.push(["setTimeout"]);
    return 17;
  };
  const clearTimeoutLike = function (timer) {
    assert.equal(this, globalThis);
    calls.push(["clearTimeout", timer]);
  };
  const client = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike,
    setTimeoutLike,
    clearTimeoutLike,
  });

  assert.deepEqual(await client.getPublicConfiguration(), { enabled: false });
  assert.deepEqual(calls, [
    ["setTimeout"],
    ["fetch", "https://api.fixture.invalid/api/web-push/config"],
    ["clearTimeout", 17],
  ]);
});

test("configuration body timeout remains transient while malformed JSON fails closed", async () => {
  let abortTimeout;
  let rejectBody;
  const body = new Promise((resolve, reject) => { rejectBody = reject; });
  const timedOut = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async () => ({ status: 200, json: () => body }),
    setTimeoutLike: (callback) => { abortTimeout = callback; return 31; },
    clearTimeoutLike: () => {},
  });
  const configuration = timedOut.getPublicConfiguration();
  await new Promise((resolve) => setImmediate(resolve));
  abortTimeout();
  rejectBody(new DOMException("aborted", "AbortError"));
  await assert.rejects(configuration, (error) =>
    error instanceof WebPushApiError && error.code === "configuration-timeout" && error.transient === true);

  const malformed = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async () => ({ status: 200, json: async () => { throw new SyntaxError("malformed"); } }),
  });
  await assert.rejects(malformed.getPublicConfiguration(), (error) =>
    error instanceof WebPushApiError && error.code === "configuration-invalid" && error.transient === false);
});

test("bootstrap applies the verified remote gate once and reuses the lifecycle", async () => {
  const remoteApi = { getPublicConfiguration: async () => ({ enabled: true, vapidPublicKey: CONFIG.vapidPublicKey }) };
  const initializeCalls = [];
  let dependencies;
  const bootstrap = createWebPushBootstrap({
    root: {},
    baseConfig: { ...CONFIG, enabled: false, vapidPublicKey: null },
    createApi: (baseUrl) => {
      assert.equal(baseUrl, CONFIG.apiBaseUrl);
      return remoteApi;
    },
    createBrowser: () => "browser",
    createStorage: () => "storage",
    createView: (config) => ({ config }),
    createLifecycle: (value) => {
      dependencies = value;
      return { initialize: async () => initializeCalls.push("initialize") };
    },
  });

  await bootstrap();
  await bootstrap();

  assert.equal(dependencies.config.enabled, true);
  assert.equal(dependencies.config.vapidPublicKey, CONFIG.vapidPublicKey);
  assert.equal(dependencies.api, remoteApi);
  assert.deepEqual(initializeCalls, ["initialize", "initialize"]);
});

test("bootstrap fails closed when public configuration cannot be verified", async () => {
  let dependencies;
  const bootstrap = createWebPushBootstrap({
    root: {},
    baseConfig: { ...CONFIG, enabled: false, vapidPublicKey: null },
    createApi: () => { throw new Error("configuration unavailable"); },
    createBrowser: () => ({}),
    createStorage: () => ({}),
    createView: () => ({}),
    createLifecycle: (value) => {
      dependencies = value;
      return { initialize: async () => {} };
    },
  });

  await bootstrap();

  assert.equal(dependencies.config.enabled, false);
  assert.equal(dependencies.config.availability, "unreachable");
  await assert.rejects(dependencies.api.register(), /disabled/);
  await assert.rejects(dependencies.api.revoke(), /disabled/);
});

test("bootstrap performs one bounded retry for transient configuration failures", async () => {
  let attempts = 0;
  const waits = [];
  let dependencies;
  const bootstrap = createWebPushBootstrap({
    root: {},
    baseConfig: { ...CONFIG, enabled: false, vapidPublicKey: null },
    createApi: () => ({
      getPublicConfiguration: async () => {
        attempts += 1;
        if (attempts === 1) throw new WebPushApiError("configuration-temporary", { transient: true });
        return { enabled: true, vapidPublicKey: CONFIG.vapidPublicKey };
      },
    }),
    createBrowser: () => ({}),
    createStorage: () => ({}),
    createView: () => ({}),
    createLifecycle: (value) => {
      dependencies = value;
      return { config: value.config, initialize: async () => {} };
    },
    wait: async (delay) => waits.push(delay),
    configurationRetryDelays: [25],
  });

  await bootstrap();

  assert.equal(attempts, 2);
  assert.deepEqual(waits, [25]);
  assert.equal(dependencies.config.availability, "available");
});

test("failed availability remains fail-closed and supports a controlled manual retry", async () => {
  let unavailable = true;
  let latestDependencies;
  const configurations = [];
  const view = { bind() {}, render() {}, configure: (config) => configurations.push(config) };
  const bootstrap = createWebPushBootstrap({
    root: {},
    baseConfig: { ...CONFIG, enabled: false, vapidPublicKey: null },
    createApi: () => ({
      getPublicConfiguration: async () => {
        if (unavailable) throw new WebPushApiError("configuration-network", { transient: true });
        return { enabled: true, vapidPublicKey: CONFIG.vapidPublicKey };
      },
    }),
    createBrowser: () => ({}),
    createStorage: () => ({}),
    createView: () => view,
    createLifecycle: (value) => {
      latestDependencies = value;
      return { config: value.config, initialize: async () => {} };
    },
    configurationRetryDelays: [],
  });

  await bootstrap();
  assert.equal(latestDependencies.config.availability, "unreachable");
  assert.equal(latestDependencies.config.availabilityDiagnostic, "configuration-network");
  unavailable = false;
  await latestDependencies.retryAvailability();
  assert.equal(latestDependencies.config.availability, "available");
  assert.deepEqual(configurations.map((config) => config.availability), ["unreachable", "available"]);
});

test("concurrent bootstrap calls share one pending lifecycle creation", async () => {
  let releaseConfiguration;
  let lifecycleCreations = 0;
  const configuration = new Promise((resolve) => { releaseConfiguration = resolve; });
  const bootstrap = createWebPushBootstrap({
    root: {},
    baseConfig: { ...CONFIG, enabled: false, vapidPublicKey: null },
    createApi: () => ({ getPublicConfiguration: () => configuration }),
    createBrowser: () => ({}),
    createStorage: () => ({}),
    createView: () => ({}),
    createLifecycle: () => {
      lifecycleCreations += 1;
      return { initialize: async () => {} };
    },
  });

  const first = bootstrap();
  const second = bootstrap();
  releaseConfiguration({ enabled: true, vapidPublicKey: CONFIG.vapidPublicKey });
  await Promise.all([first, second]);

  assert.equal(lifecycleCreations, 1);
});

const createViewFixture = (additionalSelectors = []) => {
  const selectors = [
    "status", "description", "consent", "consent-input", "transfer-consent-input", "consent-text", "privacy", "activate",
    "cancel", "copy-id", "copy-fallback", "copy-value", "copy-note", "copy-feedback",
    "retry", "export", "recovery", "recovery-id", "recovery-capability", "recover", "expiration",
    "install-help", "recovery-disclosure", ...additionalSelectors,
  ];
  const elements = new Map(selectors.map((name) => [`[data-web-push-${name}]`, {
    hidden: false, disabled: false, checked: false, value: "", textContent: "", href: "", dataset: {},
    listeners: new Map(),
    addEventListener(type, listener) { this.listeners.set(type, listener); },
    dispatch(type) { this.listeners.get(type)?.(); },
    focus() { this.focused = true; },
    select() { this.selected = true; },
    setAttribute(name, value) { this[name] = value; },
  }]));
  const root = {
    dataset: {}, attributes: new Map(),
    querySelector: (selector) => elements.get(selector) || null,
    setAttribute(name, value) { this.attributes.set(name, value); },
  };
  const download = { clicked: 0 };
  const documentLike = { createElement: () => ({ ...download, click() { download.clicked += 1; } }) };
  const urls = { created: [], revoked: [] };
  const urlLike = {
    createObjectURL(blob) { urls.created.push(blob); return "blob:synthetic"; },
    revokeObjectURL(url) { urls.revoked.push(url); },
  };
  return { root, elements, documentLike, urlLike, download, urls };
};

test("editorial controls stay gated, disclose independent actions, and disable the book action without transfer consent", () => {
  const fixture = createViewFixture(["book-choice", "book-consent", "preferences", "article-preference",
    "book-preference", "book-transfer", "book-transfer-input", "preferences-reload", "preferences-output"]);
  const element = (name) => fixture.elements.get(`[data-web-push-${name}]`);
  const calls = [];
  const view = new WebPushView(fixture.root, {
    documentLike: fixture.documentLike, urlLike: fixture.urlLike, config: BOOK_UI_CONFIG,
  });
  view.bind({ preference: (...args) => calls.push(args) });
  element("book-consent").checked = true;
  view.render({ name: "active" }, { preferences: { articles: true, book: false } });
  assert.equal(element("book-consent").checked, false);
  assert.equal(element("preferences").hidden, false);
  assert.equal(element("preferences-reload").hidden, true);
  assert.equal(element("book-preference").disabled, true);
  element("book-transfer-input").checked = true;
  element("book-transfer-input").dispatch("change");
  assert.equal(element("book-preference").disabled, false);
  element("book-preference").dispatch("click");
  element("article-preference").dispatch("click");
  assert.deepEqual(calls, [["enableBook", true], ["disableArticles"]]);
  view.preferenceFeedback("Preferências salvas.");
  assert.equal(element("preferences-output").textContent, "Preferências salvas.");
  view.setPreferencesBusy(true);
  assert.equal(element("preferences")["aria-busy"], "true");
  assert.equal(element("book-preference").disabled, true);
  view.setPreferencesBusy(false);
  view.render({ name: "capability-lost" }, { preferences: { articles: false, book: true } });
  assert.equal(element("article-preference").hidden, true);
  assert.equal(element("book-preference").dataset.action, "disableBook");
  assert.equal(element("book-transfer-input").checked, false);
  view.render({ name: "active" });
  assert.equal(element("preferences-reload").hidden, false);
  element("preferences-reload").dispatch("click");
  assert.deepEqual(calls.at(-1), ["read"]);
});

test("view binds explicit actions and renders accessible lifecycle states", () => {
  const fixture = createViewFixture();
  const calls = [];
  const view = new WebPushView(fixture.root, { documentLike: fixture.documentLike, urlLike: fixture.urlLike, config: CONFIG });
  view.bind({
    activate: (consent, transferConsent) => calls.push(["activate", consent, transferConsent]), cancel: () => calls.push(["cancel"]),
    retry: () => calls.push(["retry"]), exportRecovery: () => calls.push(["export"]),
    recover: (bundle) => calls.push(["recover", bundle]),
  });
  const consent = fixture.elements.get("[data-web-push-consent-input]");
  consent.checked = true;
  consent.dispatch("change");
  assert.equal(fixture.elements.get("[data-web-push-activate]").disabled, true);
  const transferConsent = fixture.elements.get("[data-web-push-transfer-consent-input]");
  transferConsent.checked = true;
  transferConsent.dispatch("change");
  fixture.elements.get("[data-web-push-activate]").dispatch("click");
  fixture.elements.get("[data-web-push-cancel]").dispatch("click");
  fixture.elements.get("[data-web-push-retry]").dispatch("click");
  fixture.elements.get("[data-web-push-export]").dispatch("click");
  fixture.elements.get("[data-web-push-recovery-id]").value = " sub_synthetic ";
  fixture.elements.get("[data-web-push-recovery-capability]").value = " capability ";
  fixture.elements.get("[data-web-push-recover]").dispatch("click");
  assert.deepEqual(calls, [
    ["activate", true, true], ["cancel"], ["retry"], ["export"],
    ["recover", { subscriptionId: "sub_synthetic", recoveryCapability: "capability" }],
  ]);
  view.render({ name: STATES.ACTIVE, detail: { expiresAtUtc: "2027-11-27T12:00:00Z" } }, { recoveryAvailable: true });
  assert.equal(fixture.root.dataset.state, STATES.ACTIVE);
  assert.equal(fixture.root.attributes.get("aria-busy"), "false");
  assert.equal(fixture.elements.get("[data-web-push-expiration]").hidden, false);
  view.render({ name: STATES.RECOVERY_REQUIRED });
  assert.equal(fixture.elements.get("[data-web-push-recovery]").hidden, false);
  assert.equal(fixture.elements.get("[data-web-push-privacy]").href, CONFIG.privacyNoticeUrl);
  view.render({ name: STATES.RECOVERY_REQUIRED, detail: "retry-recovery" });
  assert.match(fixture.elements.get("[data-web-push-description]").textContent, /informe novamente/);
  view.render({ name: STATES.INACTIVE });
  assert.equal(fixture.elements.get("[data-web-push-recovery]").hidden, false);
  view.render({ name: STATES.INSTALL_REQUIRED });
  assert.equal(fixture.elements.get("[data-web-push-install-help]").hidden, false);
  view.render({ name: STATES.UNSUPPORTED });
  assert.equal(fixture.elements.get("[data-web-push-install-help]").hidden, true);
});

test("view explains a failed availability check without exposing activation controls", () => {
  const fixture = createViewFixture();
  const view = new WebPushView(fixture.root, {
    documentLike: fixture.documentLike,
    urlLike: fixture.urlLike,
    config: { ...CONFIG, enabled: false, availability: "unreachable" },
  });
  view.render({ name: STATES.DISABLED });
  assert.match(fixture.elements.get("[data-web-push-status]").textContent, /temporariamente indisponível/);
  assert.equal(fixture.elements.get("[data-web-push-activate]").hidden, true);
  assert.equal(fixture.elements.get("[data-web-push-retry]").hidden, false);
});

test("view distinguishes permission, offline, revocation, recovery and unconfirmed errors", () => {
  const fixture = createViewFixture();
  const view = new WebPushView(fixture.root, {
    documentLike: fixture.documentLike, urlLike: fixture.urlLike,
    navigatorLike: { onLine: false }, config: { ...CONFIG, enabled: false, availability: "unreachable" },
  });
  const element = (name) => fixture.elements.get(`[data-web-push-${name}]`);
  view.render({ name: STATES.DISABLED });
  assert.match(element("status").textContent, /Sem conexão/);
  assert.equal(element("retry").hidden, false);
  assert.equal(element("activate").hidden, true);
  view.render({ name: STATES.INACTIVE, detail: { permission: "granted" } });
  assert.match(element("description").textContent, /já foi concedida/);
  assert.equal(element("recovery-disclosure").hidden, false);
  assert.equal(element("recovery-disclosure").open, false);
  view.render({ name: STATES.RECOVERY_REQUIRED, detail: "retry-recovery" });
  assert.equal(element("recovery-disclosure").open, true);
  assert.match(element("description").textContent, /Não foi possível confirmar/);
  view.render({ name: STATES.CANCEL_PENDING_REMOTE });
  assert.match(element("status").textContent, /não confirmado/);
  assert.equal(element("cancel").hidden, false);
  view.render({ name: STATES.CANCEL_PENDING_LOCAL });
  assert.match(element("status").textContent, /confirmada no serviço/);
  view.render({ name: STATES.ERROR, detail: "activation-uncertain" });
  assert.doesNotMatch(element("status").textContent, /confirmada|ativadas/);
  assert.match(element("description").textContent, /não foi confirmada/);
  view.render({ name: STATES.INACTIVE, detail: { canceled: true } });
  assert.match(element("status").textContent, /Cancelamento concluído/);
});

test("view exports the one-time recovery bundle without logging or navigation", () => {
  const fixture = createViewFixture();
  const view = new WebPushView(fixture.root, { documentLike: fixture.documentLike, urlLike: fixture.urlLike, config: CONFIG });
  view.downloadRecovery({ subscriptionId: ACTIVE_RECORD.subscriptionId, recoveryCapability: "recover_synthetic" });
  assert.equal(fixture.download.clicked, 1);
  assert.equal(fixture.urls.created.length, 1);
  assert.deepEqual(fixture.urls.revoked, ["blob:synthetic"]);
});

test("view copies only a valid active subscription identifier and announces success", async () => {
  const fixture = createViewFixture();
  const copied = [];
  const view = new WebPushView(fixture.root, {
    documentLike: fixture.documentLike, urlLike: fixture.urlLike,
    navigatorLike: { clipboard: { writeText: async (value) => copied.push(value) } }, config: CONFIG,
  });
  view.render({ name: STATES.ACTIVE }, { subscriptionId: ACTIVE_RECORD.subscriptionId });
  assert.equal(fixture.elements.get("[data-web-push-copy-id]").hidden, false);
  assert.equal(await view.copySubscriptionId(ACTIVE_RECORD.subscriptionId), true);
  assert.deepEqual(copied, [ACTIVE_RECORD.subscriptionId]);
  assert.equal(fixture.elements.get("[data-web-push-copy-feedback]").textContent, "Identificador copiado.");
});

test("view provides a keyboard-accessible manual copy fallback without exposing capabilities", async () => {
  const fixture = createViewFixture();
  const view = new WebPushView(fixture.root, { documentLike: fixture.documentLike, urlLike: fixture.urlLike, navigatorLike: {}, config: CONFIG });
  assert.equal(await view.copySubscriptionId(ACTIVE_RECORD.subscriptionId), false);
  const value = fixture.elements.get("[data-web-push-copy-value]");
  assert.equal(value.value, ACTIVE_RECORD.subscriptionId);
  assert.equal(value.focused, true);
  assert.equal(value.selected, true);
  assert.equal(value.value.includes("capability"), false);
});

test("browser gateway delegates only explicit browser operations", async () => {
  const subscription = {
    unsubscribe: async () => true,
    toJSON: () => ({ endpoint: "https://push.fixture.invalid/synthetic", keys: { p256dh: "public", auth: "auth" } }),
  };
  const calls = [];
  const registration = { pushManager: {
    getSubscription: async () => subscription,
    subscribe: async (options) => { calls.push(options); return subscription; },
  } };
  const windowLike = {
    isSecureContext: true, Notification: { permission: "default", requestPermission: async () => "granted" },
    PushManager: class {}, matchMedia: () => ({ matches: false }),
  };
  const gateway = new WebPushBrowserGateway({ windowLike, navigatorLike: { serviceWorker: { ready: Promise.resolve(registration) }, platform: "Linux" } });
  assert.equal((await gateway.requestPermission()), "granted");
  assert.equal(await gateway.getSubscription(), subscription);
  assert.equal(await gateway.subscribe(CONFIG.vapidPublicKey), subscription);
  assert.equal(calls[0].userVisibleOnly, true);
  assert.equal(await gateway.unsubscribe(subscription), true);
  assert.deepEqual(gateway.serializeSubscription(subscription), {
    endpoint: "https://push.fixture.invalid/synthetic", keys: { p256Dh: "public", auth: "auth" },
  });
});

test("API registration validates the exact backend contract and always clears its timeout", async () => {
  let cleared = 0;
  const validResponse = {
    subscriptionId: ACTIVE_RECORD.subscriptionId,
    cancellationCapability: ACTIVE_RECORD.cancellationCapability,
    recoveryCapability: "C".repeat(43),
    expiresAtUtc: ACTIVE_RECORD.expiresAtUtc,
  };
  const client = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async () => ({ status: 201, json: async () => validResponse }),
    setTimeoutLike: () => 42,
    clearTimeoutLike: (timer) => { assert.equal(timer, 42); cleared += 1; },
  });
  const result = await client.register({ subscription: { endpoint: "https://push.fixture.invalid/synthetic", keys: {} }, locale: "pt-BR", turnstileToken: "synthetic-token" });
  assert.equal(result.status, 201);
  assert.equal(result.data.subscriptionId, ACTIVE_RECORD.subscriptionId);
  assert.equal(cleared, 1);

  const invalid = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async () => ({ status: 201, json: async () => ({ unexpected: true }) }),
  });
  await assert.rejects(() => invalid.register({ subscription: {}, locale: "pt-BR", turnstileToken: "synthetic-token" }), /Invalid registration response/);
});

test("API timeout remains armed until the registration body is consumed", async () => {
  let resolveBody;
  let cleared = 0;
  const body = new Promise((resolve) => { resolveBody = resolve; });
  const client = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async () => ({ status: 201, json: () => body }),
    setTimeoutLike: () => 7,
    clearTimeoutLike: () => { cleared += 1; },
  });
  const registration = client.register({ subscription: {}, locale: "pt-BR", turnstileToken: "synthetic-token" });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(cleared, 0);
  resolveBody({
    subscriptionId: ACTIVE_RECORD.subscriptionId,
    cancellationCapability: ACTIVE_RECORD.cancellationCapability,
    recoveryCapability: "V".repeat(43),
    expiresAtUtc: ACTIVE_RECORD.expiresAtUtc,
  });
  await registration;
  assert.equal(cleared, 1);
});

const createIndexedDbFixture = ({ abort = false } = {}) => {
  const database = {
    objectStoreNames: { contains: () => true },
    close() {},
    transaction() {
      const transaction = {
        objectStore: () => ({
          put: () => {
            const request = { result: undefined };
            setImmediate(() => {
              request.onsuccess();
              if (abort) transaction.onabort(); else transaction.oncomplete();
            });
            return request;
          },
        }),
      };
      return transaction;
    },
  };
  return {
    open() {
      const request = { result: database };
      setImmediate(() => request.onsuccess());
      return request;
    },
  };
};

test("IndexedDB writes resolve only after transaction commit and reject aborts", async () => {
  const committed = new WebPushStorage({ indexedDBLike: createIndexedDbFixture() });
  await committed.write(ACTIVE_RECORD);
  const aborted = new WebPushStorage({ indexedDBLike: createIndexedDbFixture({ abort: true }) });
  await assert.rejects(() => aborted.write(ACTIVE_RECORD), /transaction aborted/);
});

test("registration sends the one-time challenge only in the POST header", async () => {
  const requests = [];
  const client = new WebPushApiClient({
    baseUrl: CONFIG.apiBaseUrl,
    fetchLike: async (url, options) => {
      requests.push({ url, options });
      return { status: 202 };
    },
  });
  assert.equal(client.timeoutMs, 12000);
  await assert.rejects(() => client.register({ subscription: {}, turnstileToken: "bad\r\nheader" }), /Invalid challenge token/);
  assert.equal(requests.length, 0);
  await client.register({ subscription: {}, turnstileToken: "synthetic-once" });
  assert.equal(requests[0].options.headers["X-Turnstile-Token"], "synthetic-once");
  assert.doesNotMatch(requests[0].options.body, /synthetic-once/);
  assert.equal(requests[0].options.credentials, "omit");
  assert.equal(requests[0].options.cache, "no-store");
  await client.revoke({ subscriptionId: "sub_" + "A".repeat(43), capability: "B".repeat(43) });
  assert.equal("X-Turnstile-Token" in requests[1].options.headers, false);
});

test("missing challenge blocks browser permission and registration", async () => {
  const harness = createHarness({ challengeToken: null });
  await harness.lifecycle.initialize();
  await harness.lifecycle.activate(true, true);
  assert.equal(harness.lifecycle.state.name, "error");
  assert.equal(harness.calls.permission, 0);
  assert.equal(harness.calls.subscribe, 0);
  assert.equal(harness.calls.register, 0);
});

test("challenge loads after consent, consumes token once, and fails closed on expiry", async () => {
  let callbacks;
  let retry;
  let appended = 0;
  let resets = 0;
  const elements = new Map([
    ["[data-web-push-turnstile]", {}],
    ["[data-web-push-turnstile-feedback]", { textContent: "" }],
    ["[data-web-push-turnstile-retry]", { hidden: true, addEventListener: (_event, callback) => { retry = callback; } }],
    ["[data-web-push-consent-input]", { checked: true }],
    ["[data-web-push-transfer-consent-input]", { checked: true }],
  ]);
  const windowLike = {
    trustedTypes: { createPolicy: (_name, callbacks) => ({ createScriptURL: callbacks.createScriptURL }) },
    turnstile: null,
  };
  const documentLike = {
    createElement: () => ({ set src(value) { assert.match(value, /^https:\/\/challenges\.cloudflare\.com\/turnstile\/v0\/api\.js/); } }),
    head: { append: (script) => {
      appended++;
      windowLike.turnstile = { render: (_container, options) => { callbacks = options; return "widget"; }, reset: () => { resets++; } };
      script.onload();
    } },
  };
  const challenge = new WebPushTurnstile({ querySelector: (selector) => elements.get(selector) }, { windowLike, documentLike });
  challenge.configure("test-site-key");
  assert.equal(appended, 0);
  await challenge.prepare();
  assert.equal(appended, 1);
  assert.equal(callbacks.action, "web_push_register");
  assert.equal(callbacks.language, "pt-BR");
  callbacks.callback("synthetic-once");
  assert.equal(challenge.takeToken(), "synthetic-once");
  assert.equal(challenge.takeToken(), null);
  callbacks.callback("synthetic-expired");
  callbacks["expired-callback"]();
  assert.equal(challenge.takeToken(), null);
  assert.equal(elements.get("[data-web-push-turnstile-retry]").hidden, false);
  challenge.reset();
  assert.equal(resets, 1);
  retry();
  assert.equal(resets, 2);
  elements.get("[data-web-push-consent-input]").checked = false;
  retry();
  assert.equal(resets, 2);
  assert.equal(challenge.ready, false);
  assert.match(elements.get("[data-web-push-turnstile-feedback]").textContent, /consentimentos/);
});

test("retry after consent withdrawal never loads the challenge script", async () => {
  let retry;
  let appended = 0;
  const elements = new Map([
    ["[data-web-push-turnstile]", {}],
    ["[data-web-push-turnstile-feedback]", { textContent: "" }],
    ["[data-web-push-turnstile-retry]", { hidden: false, addEventListener: (_event, callback) => { retry = callback; } }],
    ["[data-web-push-consent-input]", { checked: false }],
    ["[data-web-push-transfer-consent-input]", { checked: true }],
  ]);
  const challenge = new WebPushTurnstile(
    { querySelector: (selector) => elements.get(selector) },
    { windowLike: {}, documentLike: { head: { append: () => { appended++; } } } },
  );
  challenge.configure("test-site-key");
  retry();
  await Promise.resolve();
  assert.equal(appended, 0);
  assert.equal(challenge.ready, false);
});

test("failed Turnstile reset keeps retry visible and allows a fresh widget", async () => {
  let retry;
  let rendered = 0;
  let cleared = 0;
  const elements = new Map([
    ["[data-web-push-turnstile]", { replaceChildren: () => { cleared++; } }],
    ["[data-web-push-turnstile-feedback]", { textContent: "" }],
    ["[data-web-push-turnstile-retry]", { hidden: false, addEventListener: (_event, callback) => { retry = callback; } }],
    ["[data-web-push-consent-input]", { checked: true }],
    ["[data-web-push-transfer-consent-input]", { checked: true }],
  ]);
  const windowLike = { turnstile: {
    render: () => `widget-${++rendered}`,
    reset: () => { throw new Error("widget unavailable"); },
  } };
  const challenge = new WebPushTurnstile({ querySelector: (selector) => elements.get(selector) }, { windowLike });
  challenge.configure("test-site-key");
  await challenge.prepare();
  retry();
  assert.equal(elements.get("[data-web-push-turnstile-retry]").hidden, false);
  assert.match(elements.get("[data-web-push-turnstile-feedback]").textContent, /indisponível/);
  assert.equal(challenge.widget, null);
  assert.equal(cleared, 1);
  retry();
  await challenge.loading;
  assert.equal(rendered, 2);
});

const createConsentChallenge = ({ removalFails = false } = {}) => {
  const fixture = createViewFixture();
  const elements = fixture.elements;
  const element = name => elements.get(`[data-web-push-${name}]`);
  let cleared = 0;
  elements.set("[data-web-push-turnstile]", { replaceChildren: () => { cleared++; } });
  elements.set("[data-web-push-turnstile-feedback]", { textContent: "" });
  elements.set("[data-web-push-turnstile-retry]", { hidden: true, addEventListener() {} });
  const scripts = [], callbacks = [], removed = [];
  const windowLike = {};
  const documentLike = { createElement: () => ({}), head: { append: script => scripts.push(script) } };
  const challenge = new WebPushTurnstile(fixture.root, { windowLike, documentLike });
  challenge.configure("test-site-key");
  const view = new WebPushView(fixture.root, { documentLike: fixture.documentLike, urlLike: fixture.urlLike, config: CONFIG });
  view.challenge = challenge;
  challenge.onChange = () => view.updateActivateButton();
  view.bind({});
  view.render({ name: STATES.INACTIVE });
  const consent = (first, second) => {
    element("consent-input").checked = first;
    element("transfer-consent-input").checked = second;
    element("consent-input").dispatch("change");
  };
  const loaded = () => {
    windowLike.turnstile = {
      render: (_container, options) => { callbacks.push(options); return `widget-${callbacks.length}`; },
      remove: id => { removed.push(id); if (removalFails) throw new Error("remove failed"); },
      reset() {},
    };
    scripts.at(-1).onload();
  };
  return { challenge, view, element, consent, loaded, scripts, callbacks, removed, cleared: () => cleared };
};

test("prepare never loads a script without both consents", async () => {
  const x = createConsentChallenge();
  for (const [first, second] of [[false, false], [true, false], [false, true]]) {
    x.consent(first, second);
    await x.challenge.prepare();
    assert.equal(x.scripts.length, 0);
    assert.equal(x.challenge.ready, false);
  }
});

test("withdrawal of either consent during script load prevents rendering", async () => {
  for (const [first, second] of [[false, true], [true, false]]) {
    const x = createConsentChallenge();
    x.consent(true, true);
    const pending = x.challenge.loading;
    await Promise.resolve();
    assert.equal(x.scripts.length, 1);
    x.consent(first, second);
    const feedback = x.element("turnstile-feedback").textContent;
    x.loaded();
    await pending;
    assert.equal(x.callbacks.length, 0);
    assert.equal(x.challenge.takeToken(), null);
    assert.equal(x.element("turnstile-feedback").textContent, feedback);
    assert.equal(x.element("activate").disabled, true);
  }
});

test("rapid withdrawal and reconsent share script but render only the current generation", async () => {
  const x = createConsentChallenge();
  x.consent(true, true);
  const stale = x.challenge.loading;
  await Promise.resolve();
  x.consent(false, true);
  x.consent(true, true);
  const current = x.challenge.loading;
  assert.notEqual(stale, current);
  await Promise.resolve();
  assert.equal(x.scripts.length, 1);
  x.loaded();
  await Promise.all([stale, current]);
  assert.equal(x.callbacks.length, 1);
  x.callbacks[0].callback("fresh-token");
  assert.equal(x.challenge.takeToken(), "fresh-token");
  assert.equal(x.challenge.takeToken(), null);
});

test("withdrawal and failed removal invalidate all old callbacks and preserve the new verification", async () => {
  for (const removalFails of [false, true]) {
    const x = createConsentChallenge({ removalFails });
    x.consent(true, true);
    await Promise.resolve();
    x.loaded();
    await x.challenge.loading;
    const old = x.callbacks[0];
    old.callback("old-token");
    assert.equal(x.element("activate").disabled, false);
    x.consent(true, false);
    assert.deepEqual(x.removed, ["widget-1"]);
    assert.equal(x.cleared(), removalFails ? 1 : 0);
    assert.equal(x.challenge.ready, false);
    assert.equal(x.element("activate").disabled, true);
    const feedback = x.element("turnstile-feedback").textContent;
    old.callback("late-token");
    for (const name of ["expired-callback", "timeout-callback", "error-callback"]) old[name]();
    assert.equal(x.challenge.takeToken(), null);
    assert.equal(x.element("turnstile-feedback").textContent, feedback);
    x.consent(true, true);
    await x.challenge.loading;
    assert.equal(x.scripts.length, 1);
    assert.equal(x.callbacks.length, 2);
    x.callbacks[1].callback("new-token");
    const freshFeedback = x.element("turnstile-feedback").textContent;
    old.callback("late-token");
    for (const name of ["expired-callback", "timeout-callback", "error-callback"]) old[name]();
    assert.equal(x.element("turnstile-feedback").textContent, freshFeedback);
    assert.equal(x.challenge.takeToken(), "new-token");
  }
});

test("leaving inactive programmatically invalidates the challenge and activation controls", async () => {
  const x = createConsentChallenge();
  x.consent(true, true);
  await Promise.resolve();
  x.loaded();
  await x.challenge.loading;
  x.callbacks[0].callback("token");
  x.view.render({ name: STATES.ACTIVATING });
  assert.equal(x.element("consent-input").checked, false);
  assert.equal(x.element("transfer-consent-input").checked, false);
  assert.deepEqual(x.removed, ["widget-1"]);
  x.callbacks[0].callback("late");
  assert.equal(x.challenge.ready, false);
  assert.equal(x.element("activate").disabled, true);
});

test("stale script failure does not overwrite current generation and retry can load again", async () => {
  const x = createConsentChallenge();
  x.consent(true, true);
  const stale = x.challenge.loading;
  await Promise.resolve();
  x.consent(false, true);
  x.consent(true, true);
  const current = x.challenge.loading;
  await Promise.resolve();
  x.scripts[0].onerror();
  await Promise.all([stale, current]);
  assert.equal(x.element("turnstile-retry").hidden, false);
  assert.equal(x.challenge.loading, null);
  const retry = x.challenge.prepare();
  await Promise.resolve();
  assert.equal(x.scripts.length, 2);
  x.loaded();
  await retry;
  assert.equal(x.callbacks.length, 1);
});

test("same-origin gateway and service worker bypass are explicit", () => {
  assert.match(read("assets/js/web-push-config.mjs"), /apiBaseUrl: "\/api\/"/);
  assert.match(read("sw.js"), /pathname\.startsWith\("\/api\/"\)\) return/);
  assert.match(read("notificacoes/index.html"), /trusted-types pwa-worker web-push-turnstile/);
  assert.doesNotMatch(read("notificacoes/index.html"), /unsafe-inline|unsafe-eval/);
  const lighthouse = read(".github/workflows/lighthouse.yml");
  assert.match(lighthouse, /config\.includes\('apiBaseUrl: "\/api\/",'\)/);
  assert.equal(lighthouse.includes('apiBaseUrl: "https://'), false);
});
