const SCRIPT_URL = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
const ACTION = "web_push_register";
const ui = typeof webPushUi === "undefined" ? { language: "pt-BR", text: (value) => value } : webPushUi;

export class WebPushTurnstile {
  constructor(root, { windowLike = globalThis.window, documentLike = globalThis.document } = {}) {
    this.window = windowLike;
    this.document = documentLike;
    this.container = root?.querySelector?.("[data-web-push-turnstile]");
    this.feedback = root?.querySelector?.("[data-web-push-turnstile-feedback]");
    this.retryButton = root?.querySelector?.("[data-web-push-turnstile-retry]");
    this.consentInput = root?.querySelector?.("[data-web-push-consent-input]");
    this.bookConsentInput = root?.querySelector?.("[data-web-push-book-consent]");
    this.transferConsentInput = root?.querySelector?.("[data-web-push-transfer-consent-input]");
    this.retryButton?.addEventListener("click", () => {
      if (!this.#consented()) {
        this.invalidate();
        return;
      }
      if (this.widget !== null) {
        if (this.reset()) this.#announce("Conclua uma nova verificação.");
      } else {
        void this.prepare();
      }
    });
    this.token = null;
    this.widget = null;
    this.loading = null;
    this.scriptLoading = null;
    this.generation = 0;
    this.onChange = () => {};
  }

  configure(siteKey) {
    this.siteKey = typeof siteKey === "string" && /^[A-Za-z0-9_-]{3,100}$/.test(siteKey) ? siteKey : null;
  }

  #consented() {
    return (this.consentInput?.checked === true ||
      this.bookConsentInput?.checked === true && !this.bookConsentInput.closest("[data-web-push-book-choice]")?.hidden) &&
      this.transferConsentInput?.checked === true;
  }

  #current(generation) {
    return generation === this.generation && this.#consented();
  }

  get ready() { return this.#consented() && Boolean(this.token); }

  #announce(message, retry = false) {
    if (this.feedback) this.feedback.textContent = ui.text(message);
    if (this.retryButton) this.retryButton.hidden = !retry;
    this.onChange();
  }

  #loadScript() {
    if (this.scriptLoading) return this.scriptLoading;
    if (typeof this.window.turnstile?.render === "function") return Promise.resolve();
    const loading = new Promise((resolve, reject) => {
      const script = this.document.createElement("script");
      // A fixed URL and a dedicated Trusted Types policy keep this sink narrow.
      this.policy ??= this.window.trustedTypes?.createPolicy("web-push-turnstile", {
        createScriptURL: (value) => {
          if (value !== SCRIPT_URL) throw new TypeError("Unexpected challenge script");
          return value;
        },
      });
      script.src = this.policy ? this.policy.createScriptURL(SCRIPT_URL) : SCRIPT_URL;
      script.async = true;
      script.referrerPolicy = "no-referrer";
      script.onload = resolve;
      script.onerror = () => {
        script.remove?.();
        reject(new Error("Challenge unavailable"));
      };
      this.document.head.append(script);
    });
    const shared = loading.finally(() => {
      if (this.scriptLoading === shared) this.scriptLoading = null;
    });
    this.scriptLoading = shared;
    return shared;
  }

  #removeWidget(widget) {
    if (widget === null || widget === undefined) return;
    try {
      if (typeof this.window.turnstile?.remove !== "function") throw new Error("Challenge unavailable");
      this.window.turnstile.remove(widget);
    } catch {
      this.container?.replaceChildren?.();
    }
  }

  invalidate() {
    // Invalidate before invoking external API: even synchronous callbacks are stale.
    this.generation++;
    const widget = this.widget;
    this.widget = null;
    this.loading = null;
    this.token = null;
    this.#removeWidget(widget);
    this.#announce("Marque os dois consentimentos antes de iniciar a verificação.");
  }

  async prepare() {
    if (!this.#consented() || !this.siteKey || !this.container || this.widget !== null) return;
    if (this.loading) return this.loading;
    const generation = ++this.generation;
    const guarded = (callback) => (...args) => {
      if (this.#current(generation)) callback(...args);
    };
    const attempt = Promise.resolve().then(async () => {
      try {
        if (!this.#current(generation)) return;
        await this.#loadScript();
        if (!this.#current(generation)) return;
        if (typeof this.window.turnstile?.render !== "function") throw new Error("Challenge unavailable");
        const widget = this.window.turnstile.render(this.container, {
          sitekey: this.siteKey,
          action: ACTION,
          language: ui.language === "es-419" ? "es" : ui.language,
          size: this.window.matchMedia?.("(max-width: 600px)")?.matches ? "compact" : "flexible",
          "response-field": false,
          callback: guarded((token) => {
            this.token = typeof token === "string" && token.length > 0 && token.length <= 2048 && !/[\r\n]/.test(token) ? token : null;
            this.#announce(this.token ? "Verificação concluída. Você pode ativar as notificações." : "Verificação inválida. Tente novamente.", !this.token);
          }),
          "expired-callback": guarded(() => { this.token = null; this.#announce("Verificação expirada. Conclua uma nova verificação.", true); }),
          "timeout-callback": guarded(() => { this.token = null; this.#announce("Tempo da verificação esgotado. Tente novamente.", true); }),
          "error-callback": guarded(() => { this.token = null; this.#announce("Verificação indisponível. Tente novamente.", true); }),
        });
        if (!this.#current(generation)) {
          this.#removeWidget(widget);
          return;
        }
        if (widget === undefined || widget === null) throw new Error("Challenge unavailable");
        this.widget = widget;
      } catch {
        if (!this.#current(generation)) return;
        this.generation++;
        this.token = null;
        this.widget = null;
        this.container?.replaceChildren?.();
        this.#announce("Não foi possível carregar a verificação. Tente novamente.", true);
      }
    });
    const loading = attempt.finally(() => {
      if (this.loading === loading) this.loading = null;
    });
    this.loading = loading;
    this.#announce("Carregando verificação de segurança…");
    return loading;
  }

  takeToken() {
    const token = this.#consented() ? this.token : null;
    this.token = null;
    this.onChange();
    return token;
  }

  reset() {
    if (!this.#consented()) {
      this.invalidate();
      return false;
    }
    this.token = null;
    if (this.widget !== null) {
      try {
        if (typeof this.window.turnstile?.reset !== "function") throw new Error("Challenge unavailable");
        this.window.turnstile.reset(this.widget);
      } catch {
        this.generation++;
        const widget = this.widget;
        this.widget = null;
        this.#removeWidget(widget);
        this.#announce("Verificação indisponível. Tente novamente.", true);
        return false;
      }
    }
    this.onChange();
    return true;
  }
}
