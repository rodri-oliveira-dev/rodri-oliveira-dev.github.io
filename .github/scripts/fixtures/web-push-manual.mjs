import { WebPushLifecycle } from "/assets/js/web-push-lifecycle.mjs";
import { WebPushView } from "/assets/js/web-push-view.mjs";
import { createWebPushBootstrap } from "/assets/js/web-push-bootstrap.mjs";
import { WebPushTurnstile } from "/assets/js/web-push-turnstile.mjs";

const scenarioSelect = document.querySelector("#fixture-scenario");
const scenario = new URL(location.href).searchParams.get("scenario") || "inactive";
scenarioSelect.value = scenario;
scenarioSelect.addEventListener("change", () => {
  const url = new URL(location.href);
  url.searchParams.set("scenario", scenarioSelect.value);
  location.assign(url);
});

const config = Object.freeze({
  enabled: false,
  locale: "pt-BR",
  purposeId: "new-articles-pt-br",
  consentVersion: "1.3.0",
  privacyNoticeVersion: "1.3.0",
  consentText: "Aceito o consentimento sintético para avaliar esta interface local.",
  privacyNoticeUrl: "https://fixture.invalid/privacy",
  apiBaseUrl: "/api/",
  turnstileSiteKey: "1x00000000000000000000AA",
  vapidPublicKey: null,
});
const activeRecord = Object.freeze({
  subscriptionId: "sub_" + "A".repeat(43),
  cancellationCapability: "B".repeat(43),
  expiresAtUtc: "2099-11-27T12:00:00Z",
  remoteRevoked: false,
});

let stored = ["active", "backend-unavailable", "cleanup-error"].includes(scenario)
  ? activeRecord
  : scenario === "expired"
    ? { ...activeRecord, expiresAtUtc: "2025-01-01T00:00:00Z" }
    : null;
let subscription = ["active", "expired", "backend-unavailable", "cleanup-error", "recovery-required"].includes(scenario)
  ? Object.freeze({ synthetic: true })
  : null;

const browser = {
  getCapabilities: () => ({
    supported: !["install-required", "unsupported"].includes(scenario),
    installRequired: scenario === "install-required",
    permission: scenario === "permission-denied" ? "denied" : scenario === "permission-granted" ? "granted" : "default",
  }),
  requestPermission: async () => "granted",
  getBookClickVersion: async () => scenario === "book-preferences" ? 1 : null,
  getSubscription: async () => subscription,
  subscribe: async () => {
    subscription = Object.freeze({ synthetic: true });
    return subscription;
  },
  unsubscribe: async () => {
    if (scenario === "cleanup-error") return false;
    subscription = null;
    return true;
  },
  serializeSubscription: () => ({
    endpoint: "https://push.fixture.invalid/synthetic",
    keys: { p256Dh: "synthetic-p256dh", auth: "synthetic-auth" },
  }),
};
const storage = {
  read: async () => stored,
  write: async (record) => { stored = structuredClone(record); },
  clear: async () => { stored = null; },
};

const root = document.querySelector("[data-web-push]");
root.querySelector("[data-web-push-privacy]").addEventListener("click", (event) => event.preventDefault());
const bootstrap = createWebPushBootstrap({
  root,
  baseConfig: config,
  createBrowser: () => browser,
  createStorage: () => storage,
  createView: (resolvedConfig) => new WebPushView(root, { config: resolvedConfig }),
  createChallenge: () => new URL(location.href).searchParams.get("challenge") === "real"
    ? new WebPushTurnstile(root)
    : {
      ready: true,
      configure: () => {},
      prepare: () => {},
      invalidate: () => {},
      reset: () => {},
      takeToken: () => "synthetic-token",
    },
  createLifecycle: (dependencies) => new WebPushLifecycle({
    ...dependencies,
    retryDelays: [],
    wait: async () => {},
    now: () => Date.parse("2026-11-27T12:00:00Z"),
  }),
  configurationRetryDelays: [25],
  wait: (delay) => new Promise((resolve) => globalThis.setTimeout(resolve, delay)),
});
await bootstrap();
window.__webPushFixtureReady = true;
