const DATABASE_NAME = "rodrigo-portfolio-web-push";
const STORE_NAME = "lifecycle";
const RECORD_KEY = "current";

const base64UrlToUint8Array = (value) => {
  if (typeof value !== "string" || !/^[A-Za-z0-9_-]{43,200}$/.test(value)) {
    throw new Error("Invalid public key");
  }
  const padding = "=".repeat((4 - value.length % 4) % 4);
  const decoded = atob((value + padding).replaceAll("-", "+").replaceAll("_", "/"));
  return Uint8Array.from(decoded, (character) => character.codePointAt(0));
};

const isAppleMobileContext = (navigatorLike) => {
  const platform = navigatorLike.userAgentData?.platform || navigatorLike.platform || "";
  const touchPoints = Number(navigatorLike.maxTouchPoints || 0);
  const userAgent = navigatorLike.userAgent || "";
  return (/^(iPhone|iPad|iPod)$/i.test(platform) ||
    (/^MacIntel$/i.test(platform) && touchPoints > 1) ||
    (/iPhone|iPad|iPod/i.test(userAgent) && touchPoints > 0));
};

export const detectWebPushCapabilities = ({ windowLike = window, navigatorLike = navigator } = {}) => {
  const secure = windowLike.isSecureContext === true;
  const serviceWorker = "serviceWorker" in navigatorLike;
  const notifications = "Notification" in windowLike;
  const pushManager = "PushManager" in windowLike;
  const standalone = navigatorLike.standalone === true ||
    windowLike.matchMedia?.("(display-mode: standalone)")?.matches === true;
  const appleMobile = isAppleMobileContext(navigatorLike);
  return Object.freeze({
    supported: secure && serviceWorker && notifications && pushManager && (!appleMobile || standalone),
    installRequired: secure && serviceWorker && notifications && appleMobile && !standalone,
    permission: notifications ? windowLike.Notification.permission : "unsupported",
  });
};

export class WebPushBrowserGateway {
  constructor({ windowLike = window, navigatorLike = navigator } = {}) {
    this.window = windowLike;
    this.navigator = navigatorLike;
  }

  getCapabilities() {
    return detectWebPushCapabilities({ windowLike: this.window, navigatorLike: this.navigator });
  }

  requestPermission() {
    return this.window.Notification.requestPermission();
  }

  async getSubscription() {
    const registration = await this.navigator.serviceWorker.ready;
    return registration.pushManager.getSubscription();
  }

  async subscribe(vapidPublicKey) {
    const registration = await this.navigator.serviceWorker.ready;
    return registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: base64UrlToUint8Array(vapidPublicKey),
    });
  }

  getAuthorialClickVersion() {
    return this.#getClickVersion("WEB_PUSH_AUTHORIAL_CLICK_VERSION");
  }

  getBookClickVersion() {
    return this.#getClickVersion("WEB_PUSH_BOOK_CLICK_VERSION");
  }

  async #getClickVersion(type) {
    const origin = "https://rodrioliveira.com";
    if (this.window.location?.origin !== origin || typeof this.window.MessageChannel !== "function") return null;
    const registration = await this.navigator.serviceWorker.getRegistration?.(origin + "/");
    const active = registration?.active;
    if (registration?.scope !== origin + "/" || active?.scriptURL !== origin + "/sw.js") return null;
    const channel = new this.window.MessageChannel();
    return new Promise((resolve) => {
      const finish = (version) => {
        this.window.clearTimeout(timeout);
        channel.port1.close();
        resolve(version);
      };
      const timeout = this.window.setTimeout(() => finish(null), 1000);
      channel.port1.onmessage = ({ data }) => finish(data === 1 && registration.active === active ? 1 : null);
      try {
        active.postMessage({ type }, [channel.port2]);
      } catch {
        finish(null);
      }
    });
  }

  unsubscribe(subscription) {
    return subscription.unsubscribe();
  }

  serializeSubscription(subscription) {
    const serialized = subscription.toJSON();
    return {
      endpoint: serialized.endpoint,
      keys: {
        p256Dh: serialized.keys?.p256dh,
        auth: serialized.keys?.auth,
      },
    };
  }
}

const parseJsonSafely = async (response, { propagateTransportFailure = false } = {}) => {
  try {
    return await response.json();
  } catch (error) {
    if (propagateTransportFailure && !(error instanceof SyntaxError)) throw error;
    return null;
  }
};

const exactRegistrationResponse = (data) => data &&
  !Array.isArray(data) &&
  JSON.stringify(Object.keys(data).sort((left, right) => left.localeCompare(right))) === JSON.stringify(["cancellationCapability", "expiresAtUtc", "recoveryCapability", "subscriptionId"]) &&
  /^sub_[A-Za-z0-9_-]{43}$/.test(data.subscriptionId) &&
  /^[A-Za-z0-9_-]{43}$/.test(data.cancellationCapability) &&
  /^[A-Za-z0-9_-]{43}$/.test(data.recoveryCapability) &&
  typeof data.expiresAtUtc === "string" && Number.isFinite(Date.parse(data.expiresAtUtc));

const exactPublicConfiguration = (data) => {
  if (!data || Array.isArray(data) || typeof data.enabled !== "boolean") return false;
  const keys = Object.keys(data).sort((left, right) => left.localeCompare(right));
  if (data.enabled === false) return JSON.stringify(keys) === JSON.stringify(["enabled"]);
  return JSON.stringify(keys) === JSON.stringify(["enabled", "vapidPublicKey"]) &&
    /^[A-Za-z0-9_-]{87}$/.test(data.vapidPublicKey);
};

export class WebPushApiError extends Error {
  constructor(code, { transient = false } = {}) {
    super("Web Push request failed");
    this.name = "WebPushApiError";
    this.code = code;
    this.transient = transient;
  }
}

const globalInvocation = (dependency, label) => {
  if (typeof dependency !== "function") throw new TypeError(`Invalid ${label} dependency`);
  return (...args) => Reflect.apply(dependency, globalThis, args);
};

export class WebPushApiClient {
  constructor({
    baseUrl,
    fetchLike = globalThis.fetch,
    // Worker may spend 2 s on Siteverify, 2 s on Entra, and 5 s on Azure.
    timeoutMs = 12000,
    AbortControllerLike = globalThis.AbortController,
    setTimeoutLike = globalThis.setTimeout,
    clearTimeoutLike = globalThis.clearTimeout,
  }) {
    const origin = globalThis.location?.origin;
    const parsed = baseUrl === "/api/" && origin ? new URL(baseUrl, origin) : new URL(baseUrl);
    const localHttp = parsed.protocol === "http:" && ["localhost", "127.0.0.1"].includes(parsed.hostname);
    if ((!localHttp && parsed.protocol !== "https:") ||
        parsed.username || parsed.password || parsed.search || parsed.hash || parsed.pathname !== "/api/") {
      throw new Error("Invalid Web Push API configuration");
    }
    this.endpoint = new URL("subscriptions", parsed.href.endsWith("/") ? parsed : parsed.href + "/").href;
    this.configurationEndpoint = new URL("web-push/config", parsed.href.endsWith("/") ? parsed : parsed.href + "/").href;
    // Browser-native functions require Window/WorkerGlobalScope as their receiver.
    // Wrapping them also keeps dependency injection available to unit tests.
    this.fetch = globalInvocation(fetchLike, "fetch");
    this.timeoutMs = timeoutMs;
    this.AbortController = AbortControllerLike;
    this.setTimeout = globalInvocation(setTimeoutLike, "setTimeout");
    this.clearTimeout = globalInvocation(clearTimeoutLike, "clearTimeout");
  }

  async getPublicConfiguration() {
    const controller = new this.AbortController();
    const timeout = this.setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      let response;
      try {
        response = await this.fetch(this.configurationEndpoint, {
          method: "GET",
          credentials: "omit",
          cache: "no-store",
          redirect: "error",
          referrerPolicy: "no-referrer",
          signal: controller.signal,
        });
      } catch (error) {
        throw new WebPushApiError(
          controller.signal.aborted || error?.name === "AbortError"
            ? "configuration-timeout"
            : "configuration-network",
          { transient: true },
        );
      }
      if (response.status !== 200) {
        const transient = response.status === 408 || response.status === 429 || response.status >= 500;
        throw new WebPushApiError(transient ? "configuration-temporary" : "configuration-rejected", { transient });
      }
      let data;
      try {
        data = await parseJsonSafely(response, { propagateTransportFailure: true });
      } catch {
        throw new WebPushApiError(
          controller.signal.aborted ? "configuration-timeout" : "configuration-network",
          { transient: true },
        );
      }
      if (!exactPublicConfiguration(data)) {
        throw new WebPushApiError("configuration-invalid");
      }
      const authorialClickEnabled = data.enabled && response.headers?.get("X-Web-Push-Authorial-Click") === "1";
      const bookPreferencesSupported = data.enabled && response.headers?.get("X-Web-Push-Book-Preferences") === "1";
      const bookClickEnabled = bookPreferencesSupported && response.headers.get("X-Web-Push-Book-Click") === "1";
      return Object.freeze({
        ...data,
        ...(authorialClickEnabled ? { authorialClickEnabled } : {}),
        ...(bookPreferencesSupported ? { bookPreferencesSupported, bookClickEnabled } : {}),
      });
    } finally {
      this.clearTimeout(timeout);
    }
  }

  async register({ subscription, turnstileToken, ...consent }) {
    if (typeof turnstileToken !== "string" || turnstileToken.length < 1 || turnstileToken.length > 2048 || /[\r\n]/.test(turnstileToken)) {
      throw new Error("Invalid challenge token");
    }
    const result = await this.#request("POST", { ...subscription, ...consent, consentGranted: true, consentMethod: "explicit-button" }, turnstileToken);
    if (result.status === 201 && !exactRegistrationResponse(result.data)) throw new Error("Invalid registration response");
    return result;
  }

  async revoke({ subscriptionId, capability }) {
    if (!/^sub_[A-Za-z0-9_-]{43}$/.test(subscriptionId) || !/^[A-Za-z0-9_-]{43}$/.test(capability)) {
      throw new Error("Invalid revocation credentials");
    }
    const result = await this.#request("DELETE", { subscriptionId, capability });
    return { status: result.status };
  }

  async preferences(body) {
    const result = await this.#request("PATCH", body);
    const data = result.data;
    if (result.status !== 200 || !data || Object.keys(data).length !== 2 ||
        typeof data.articles !== "boolean" || typeof data.book !== "boolean") {
      throw new Error("Unconfirmed push preferences");
    }
    return Object.freeze({ articles: data.articles, book: data.book });
  }

  async #request(method, body, turnstileToken = null) {
    const serializedBody = JSON.stringify(body);
    const maximumBodyBytes = method === "POST" ? 8192 : 512;
    if (new TextEncoder().encode(serializedBody).byteLength > maximumBodyBytes) {
      throw new Error("Web Push request exceeds contract limit");
    }
    const controller = new this.AbortController();
    const timeout = this.setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      const response = await this.fetch(this.endpoint, {
        method,
        headers: { "Content-Type": "application/json", ...(method === "POST" ? { "X-Turnstile-Token": turnstileToken } : {}) },
        body: serializedBody,
        credentials: "omit",
        cache: "no-store",
        redirect: "error",
        referrerPolicy: "no-referrer",
        signal: controller.signal,
      });
      const expectsJson = method === "POST" && response.status === 201 || method === "PATCH" && response.status === 200;
      const data = expectsJson ? await parseJsonSafely(response) : null;
      return { status: response.status, data };
    } finally {
      this.clearTimeout(timeout);
    }
  }
}

export class WebPushStorage {
  constructor({ indexedDBLike = indexedDB } = {}) {
    this.indexedDB = indexedDBLike;
  }

  async read() {
    return this.#transaction("readonly", (store) => store.get(RECORD_KEY));
  }

  async write(record) {
    // Endpoint, PushSubscription keys and recovery capability are deliberately excluded.
    const safeRecord = {
      subscriptionId: record.subscriptionId,
      expiresAtUtc: record.expiresAtUtc,
      remoteRevoked: record.remoteRevoked === true,
      ...(record.remoteRevoked === true ? {} : { cancellationCapability: record.cancellationCapability }),
    };
    await this.#transaction("readwrite", (store) => store.put(safeRecord, RECORD_KEY));
  }

  async clear() {
    await this.#transaction("readwrite", (store) => store.delete(RECORD_KEY));
  }

  #open() {
    return new Promise((resolve, reject) => {
      const request = this.indexedDB.open(DATABASE_NAME, 1);
      request.onupgradeneeded = () => {
        if (!request.result.objectStoreNames.contains(STORE_NAME)) request.result.createObjectStore(STORE_NAME);
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(new Error("Web Push storage unavailable"));
      request.onblocked = () => reject(new Error("Web Push storage blocked"));
    });
  }

  async #transaction(mode, operation) {
    const database = await this.#open();
    try {
      return await new Promise((resolve, reject) => {
        const transaction = database.transaction(STORE_NAME, mode);
        const request = operation(transaction.objectStore(STORE_NAME));
        let result = null;
        request.onsuccess = () => { result = request.result ?? null; };
        request.onerror = () => reject(new Error("Web Push storage operation failed"));
        transaction.oncomplete = () => resolve(result);
        transaction.onabort = () => reject(new Error("Web Push storage transaction aborted"));
      });
    } finally {
      database.close();
    }
  }
}

export { base64UrlToUint8Array, exactPublicConfiguration, isAppleMobileContext };
