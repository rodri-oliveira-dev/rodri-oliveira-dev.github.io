const SCRIPT_URL = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
const ACTION = "web_push_register";

export class WebPushTurnstile {
  constructor(root, { windowLike = globalThis.window, documentLike = globalThis.document } = {}) {
    this.window = windowLike;
    this.document = documentLike;
    this.container = root?.querySelector?.("[data-web-push-turnstile]");
    this.feedback = root?.querySelector?.("[data-web-push-turnstile-feedback]");
    this.retryButton = root?.querySelector?.("[data-web-push-turnstile-retry]");
    this.consentInput = root?.querySelector?.("[data-web-push-consent-input]");
    this.transferConsentInput = root?.querySelector?.("[data-web-push-transfer-consent-input]");
    this.retryButton?.addEventListener("click", () => {
      if (!this.consentInput?.checked || !this.transferConsentInput?.checked) {
        this.token = null;
        this.#announce("Marque os dois consentimentos antes de tentar novamente.");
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
    this.onChange = () => {};
  }

  configure(siteKey) {
    this.siteKey = typeof siteKey === "string" && /^[A-Za-z0-9_-]{3,100}$/.test(siteKey) ? siteKey : null;
  }

  get ready() { return Boolean(this.token); }

  #announce(message, retry = false) {
    if (this.feedback) this.feedback.textContent = message;
    if (this.retryButton) this.retryButton.hidden = !retry;
    this.onChange();
  }

  async prepare() {
    if (!this.siteKey || !this.container) return;
    if (this.widget !== null) return;
    if (this.loading) return this.loading;
    this.#announce("Carregando verificação de segurança…");
    const loading = (async () => {
      try {
        if (!this.window.turnstile) {
          await new Promise((resolve, reject) => {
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
            script.onerror = () => reject(new Error("Challenge unavailable"));
            this.document.head.append(script);
          });
        }
        if (typeof this.window.turnstile?.render !== "function") throw new Error("Challenge unavailable");
        this.widget = this.window.turnstile.render(this.container, {
          sitekey: this.siteKey,
          action: ACTION,
          language: "pt-BR",
          size: this.window.matchMedia?.("(max-width: 600px)")?.matches ? "compact" : "flexible",
          "response-field": false,
          callback: (token) => {
            this.token = typeof token === "string" && token.length <= 2048 && !/[\r\n]/.test(token) ? token : null;
            this.#announce(this.token ? "Verificação concluída. Você pode ativar as notificações." : "Verificação inválida. Tente novamente.", !this.token);
          },
          "expired-callback": () => { this.token = null; this.#announce("Verificação expirada. Conclua uma nova verificação.", true); },
          "timeout-callback": () => { this.token = null; this.#announce("Tempo da verificação esgotado. Tente novamente.", true); },
          "error-callback": () => { this.token = null; this.#announce("Verificação indisponível. Tente novamente.", true); },
        });
        if (this.widget === undefined) throw new Error("Challenge unavailable");
      } catch {
        this.widget = null;
        this.#announce("Não foi possível carregar a verificação. Tente novamente.", true);
      }
    })();
    this.loading = loading.finally(() => { this.loading = null; });
    return this.loading;
  }

  takeToken() {
    const token = this.token;
    this.token = null;
    this.onChange();
    return token;
  }

  reset() {
    this.token = null;
    if (this.widget !== null) {
      try {
        if (typeof this.window.turnstile?.reset !== "function") throw new Error("Challenge unavailable");
        this.window.turnstile.reset(this.widget);
      } catch {
        this.widget = null;
        this.container?.replaceChildren?.();
        this.#announce("Verificação indisponível. Tente novamente.", true);
        return false;
      }
    }
    this.onChange();
    return true;
  }
}
