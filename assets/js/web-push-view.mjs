const CONTENT = Object.freeze({
  disabled: ["Notificações desabilitadas", "Este serviço está desabilitado no momento. Nenhuma permissão será solicitada."],
  checking: ["Verificando disponibilidade", "Aguarde enquanto verificamos os recursos deste navegador."],
  "install-required": ["Instalação necessária no iPhone ou iPad", "Adicione este site à Tela de Início e abra-o pelo novo ícone antes de ativar notificações."],
  unsupported: ["Navegador incompatível", "Este navegador ou contexto não oferece os recursos necessários. Você pode continuar lendo os artigos sem notificações."],
  inactive: ["Você não está inscrito", "Se quiser receber avisos de novos artigos em português brasileiro, revise os consentimentos e ative por escolha própria. O navegador poderá pedir permissão depois do seu clique."],
  "permission-denied": ["Permissão bloqueada", "O navegador ou sistema bloqueou as notificações. Revise a permissão nas configurações para poder ativar depois; esta página não fará outra solicitação automaticamente."],
  activating: ["Ativando notificações", "Conclua a solicitação do navegador. Não feche esta página."],
  active: ["Inscrição confirmada", "Este navegador está inscrito para receber avisos de novos artigos em português brasileiro até a data informada."],
  "capability-lost": ["Notificações sem suporte neste contexto", "A inscrição ainda pode ser cancelada no serviço, mesmo que este navegador tenha perdido a capacidade local."],
  "canceling-remote": ["Cancelando notificações", "Primeiro estamos revogando a inscrição no serviço."],
  "canceling-local": ["Finalizando cancelamento", "A revogação foi aceita. Agora estamos removendo a inscrição deste navegador."],
  "cancel-pending-remote": ["Cancelamento não confirmado", "Não foi possível confirmar a revogação no serviço. Seus dados de cancelamento foram preservados para tentar novamente."],
  "cancel-pending-local": ["Revogação confirmada no serviço", "O serviço aceitou o cancelamento, mas este navegador ainda precisa concluir a limpeza local. Tente novamente."],
  expired: ["Consentimento expirado", "A inscrição não será renovada automaticamente. Você ainda pode finalizar o cancelamento."],
  "recovery-required": ["Recuperação necessária", "A inscrição local não possui os dados necessários para gerenciamento. Use sua credencial de recuperação ou o canal de contato."],
  error: ["Não foi possível verificar a inscrição", "O estado da inscrição não foi confirmado. Tente verificar novamente; nenhuma reinscrição será feita automaticamente."],
});

const BUSY_STATES = new Set(["checking", "activating", "canceling-remote", "canceling-local"]);
const ui = typeof webPushUi === "undefined" ? { language: "pt-BR", text: (value) => value } : webPushUi;

export class WebPushView {
  constructor(root, { documentLike = document, urlLike = URL, navigatorLike = globalThis.navigator, config = {} } = {}) {
    this.root = root;
    this.document = documentLike;
    this.url = urlLike;
    this.navigator = navigatorLike;
    this.status = root.querySelector("[data-web-push-status]");
    this.description = root.querySelector("[data-web-push-description]");
    this.consent = root.querySelector("[data-web-push-consent]");
    this.consentInput = root.querySelector("[data-web-push-consent-input]");
    this.bookChoice = root.querySelector("[data-web-push-book-choice]");
    this.bookConsentInput = root.querySelector("[data-web-push-book-consent]");
    this.preferences = root.querySelector("[data-web-push-preferences]");
    this.articlePreference = root.querySelector("[data-web-push-article-preference]");
    this.bookPreference = root.querySelector("[data-web-push-book-preference]");
    this.bookTransfer = root.querySelector("[data-web-push-book-transfer]");
    this.bookTransferInput = root.querySelector("[data-web-push-book-transfer-input]");
    this.preferencesReload = root.querySelector("[data-web-push-preferences-reload]");
    this.preferencesOutput = root.querySelector("[data-web-push-preferences-output]");
    this.transferConsentInput = root.querySelector("[data-web-push-transfer-consent-input]");
    this.consentText = root.querySelector("[data-web-push-consent-text]");
    this.privacyLink = root.querySelector("[data-web-push-privacy]");
    this.installHelp = root.querySelector("[data-web-push-install-help]");
    this.activateButton = root.querySelector("[data-web-push-activate]");
    this.cancelButton = root.querySelector("[data-web-push-cancel]");
    this.copyIdButton = root.querySelector("[data-web-push-copy-id]");
    this.copyFallback = root.querySelector("[data-web-push-copy-fallback]");
    this.copyValue = root.querySelector("[data-web-push-copy-value]");
    this.copyNote = root.querySelector("[data-web-push-copy-note]");
    this.copyFeedback = root.querySelector("[data-web-push-copy-feedback]");
    this.retryButton = root.querySelector("[data-web-push-retry]");
    this.exportButton = root.querySelector("[data-web-push-export]");
    this.recovery = root.querySelector("[data-web-push-recovery]");
    this.recoveryDisclosure = root.querySelector("[data-web-push-recovery-disclosure]");
    this.recoveryId = root.querySelector("[data-web-push-recovery-id]");
    this.recoveryCapability = root.querySelector("[data-web-push-recovery-capability]");
    this.recoveryButton = root.querySelector("[data-web-push-recover]");
    this.challengeContainer = root.querySelector("[data-web-push-challenge]");
    this.bound = false;
    this.actions = null;
    this.configure(config);
  }

  configure(config = {}) {
    this.availability = config.availability;
    this.bookPreferencesSupported = config.bookPreferencesSupported === true;
    this.bookClickEnabled = config.bookClickEnabled === true;
    if (this.bookChoice) this.bookChoice.hidden = !this.bookClickEnabled;
    this.root.dataset.availability = config.availabilityDiagnostic || config.availability || "unknown";
    if (config.enabled === true && typeof config.consentText === "string" && typeof config.privacyNoticeUrl === "string") {
      const consent = ui.text(config.consentText);
      this.consentText.textContent = consent;
      if (consent === config.consentText && ui.language !== "pt-BR") this.consentText.setAttribute("lang", "pt-BR");
      else this.consentText.removeAttribute?.("lang");
      this.privacyLink.href = ui.href ? ui.href(config.privacyNoticeUrl) : config.privacyNoticeUrl;
      this.privacyLink.hidden = false;
    }
  }

  bind(actions) {
    this.actions = actions;
    if (this.bound) return;
    this.bound = true;
    this.activateButton?.addEventListener("click", () => this.actions.activate(
      this.consentInput.checked === true, this.transferConsentInput.checked === true,
      this.bookClickEnabled && this.bookConsentInput?.checked === true));
    this.articlePreference?.addEventListener("click", () => this.actions.preference(this.articlePreference.dataset.action));
    this.bookPreference?.addEventListener("click", () => this.actions.preference(
      this.bookPreference.dataset.action, this.bookTransferInput?.checked === true));
    this.bookTransferInput?.addEventListener("change", () => this.updatePreferenceButtons());
    this.preferencesReload?.addEventListener("click", () => this.actions.preference("read"));
    this.cancelButton?.addEventListener("click", () => this.actions.cancel());
    this.copyIdButton?.addEventListener("click", () => this.actions.copySubscriptionId());
    this.retryButton?.addEventListener("click", () => this.actions.retry());
    this.exportButton?.addEventListener("click", () => this.actions.exportRecovery());
    this.recoveryButton?.addEventListener("click", () => {
      const bundle = {
        subscriptionId: this.recoveryId.value.trim(),
        recoveryCapability: this.recoveryCapability.value.trim(),
      };
      this.recoveryId.value = "";
      this.recoveryCapability.value = "";
      this.actions.recover(bundle);
    });
    const consentChanged = () => {
      const consented = this.root.dataset.state === "inactive" && this.hasEditorialChoice() && this.transferConsentInput.checked;
      if (consented) this.challenge?.prepare();
      else this.challenge?.invalidate();
      this.updateActivateButton();
    };
    this.consentInput?.addEventListener("change", consentChanged);
    this.transferConsentInput?.addEventListener("change", consentChanged);
    this.bookConsentInput?.addEventListener("change", consentChanged);
  }

  updateActivateButton() {
    this.activateButton.disabled = this.root.dataset.state !== "inactive" ||
      !(this.hasEditorialChoice() && this.transferConsentInput.checked && this.challenge?.ready);
  }

  hasEditorialChoice() {
    return this.consentInput.checked || this.bookClickEnabled && this.bookConsentInput?.checked;
  }

  preferenceFeedback(message) {
    if (this.preferencesOutput) this.preferencesOutput.textContent = ui.text(message);
  }

  setPreferencesBusy(value) {
    this.preferencesBusy = value;
    this.preferences?.setAttribute("aria-busy", String(value));
    this.updatePreferenceButtons();
  }

  updatePreferenceButtons() {
    if (!this.preferences) return;
    this.articlePreference.disabled = this.preferencesBusy === true;
    this.bookPreference.disabled = this.preferencesBusy === true ||
      this.bookPreference.dataset.action === "enableBook" && !this.bookTransferInput.checked;
    this.preferencesReload.disabled = this.preferencesBusy === true;
  }

  renderPreferences(state, choices) {
    if (!this.preferences) return;
    const active = state === "active";
    this.preferences.hidden = !this.bookPreferencesSupported || !(active || state === "capability-lost");
    this.preferencesReload.hidden = choices !== null;
    this.articlePreference.hidden = !choices || (!active && !choices.articles);
    this.bookPreference.hidden = !choices || (!choices.book && !(active && this.bookClickEnabled));
    this.bookTransfer.hidden = !choices || choices.book || this.bookPreference.hidden;
    if (this.bookTransfer.hidden) this.bookTransferInput.checked = false;
    this.articlePreference.dataset.action = choices?.articles ? "disableArticles" : "enableArticles";
    this.bookPreference.dataset.action = choices?.book ? "disableBook" : "enableBook";
    this.articlePreference.textContent = ui.text(choices?.articles ? "Desativar avisos de artigos" : "Ativar avisos de artigos");
    this.bookPreference.textContent = ui.text(choices?.book ? "Desativar avisos do livro" : "Ativar avisos do livro");
    this.updatePreferenceButtons();
  }

  render(state, { recoveryAvailable = false, subscriptionId = null, preferences = null } = {}) {
    let [status, defaultDescription] = CONTENT[state.name] || CONTENT.error;
    if (state.name === "disabled" && this.availability === "unreachable") {
      const offline = this.navigator?.onLine === false;
      status = offline ? "Sem conexão para verificar" : "Serviço temporariamente indisponível";
      defaultDescription = offline
        ? "Este dispositivo informa que está sem conexão. O estado da inscrição não foi confirmado; reconecte-se e tente novamente."
        : "Não foi possível confirmar a disponibilidade agora. Nenhuma permissão será solicitada; tente novamente mais tarde.";
    }
    if (state.name === "inactive" && state.detail?.permission === "granted") {
      defaultDescription = "A permissão do navegador já foi concedida, mas não há inscrição confirmada neste dispositivo. Revise os consentimentos e ative se quiser avisos de novos artigos em português brasileiro.";
    }
    if (state.name === "inactive" && state.detail?.canceled === true) {
      status = "Cancelamento concluído";
      defaultDescription = "O serviço aceitou a revogação e a inscrição local foi removida. Você não está inscrito neste navegador.";
    }
    if (this.bookPreferencesSupported && state.name === "active") {
      defaultDescription = "Gerencie neste navegador os avisos de artigos e de edições do livro.";
    } else if (this.bookClickEnabled && state.name === "inactive" && !state.detail?.canceled) {
      defaultDescription = "Escolha os avisos que deseja receber. O navegador poderá pedir permissão após seu clique.";
    }
    const description = state.name === "error" && state.detail === "book-worker-incompatible"
      ? "Atualize o site para ativar os avisos do livro."
      : state.name === "recovery-required" && state.detail === "retry-recovery"
      ? "Não foi possível confirmar a revogação. Por segurança, informe novamente o identificador e a credencial de recuperação."
      : state.name === "recovery-required" && state.detail === "local-storage-failed"
        ? "O serviço confirmou a inscrição, mas este navegador não conseguiu guardar os dados de gerenciamento. Salve a credencial de recuperação e use-a para cancelar."
      : state.name === "error" && state.detail === "activation-uncertain"
        ? "Houve uma falha de comunicação durante a ativação. A inscrição não foi confirmada; nenhuma nova tentativa será feita automaticamente."
        : state.name === "error" && state.detail === "permission-request-failed"
          ? "O navegador não concluiu o pedido de permissão. Verifique suas configurações e tente novamente quando quiser."
          : state.name === "error" && state.detail === "storage-unavailable"
            ? "Não foi possível ler os dados locais para cancelar. Tente verificar novamente quando o armazenamento estiver disponível."
        : defaultDescription;
    this.status.textContent = ui.text(status);
    this.description.textContent = ui.text(description);
    this.root.dataset.state = state.name;
    this.renderPreferences(state.name, preferences);
    this.root.setAttribute("aria-busy", String(BUSY_STATES.has(state.name)));

    const inactive = state.name === "inactive";
    const cancelable = ["active", "capability-lost", "expired", "cancel-pending-remote"].includes(state.name);
    this.consent.hidden = !inactive;
    if (this.challengeContainer) this.challengeContainer.hidden = !inactive;
    this.activateButton.hidden = !inactive;
    if (!inactive) {
      this.consentInput.checked = false;
      if (this.bookConsentInput) this.bookConsentInput.checked = false;
      this.transferConsentInput.checked = false;
      this.challenge?.invalidate();
    }
    this.updateActivateButton();
    this.cancelButton.hidden = !cancelable;
    this.cancelButton.textContent = ui.text(state.name === "cancel-pending-remote" ? "Tentar cancelar novamente" : "Cancelar notificações");
    if (this.installHelp) this.installHelp.hidden = state.name !== "install-required";
    const canCopy = state.name === "active" && /^sub_[A-Za-z0-9_-]{43}$/.test(subscriptionId || "");
    if (this.copyIdButton) this.copyIdButton.hidden = !canCopy;
    if (this.copyNote) this.copyNote.hidden = !canCopy;
    if (!canCopy) {
      if (this.copyFallback) this.copyFallback.hidden = true;
      if (this.copyValue) this.copyValue.value = "";
      if (this.copyFeedback) this.copyFeedback.textContent = "";
    }
    this.retryButton.hidden = !(state.name === "disabled" && this.availability === "unreachable") &&
      !["cancel-pending-local", "error"].includes(state.name);
    this.exportButton.hidden = !recoveryAvailable;
    this.recovery.hidden = !["inactive", "recovery-required"].includes(state.name);
    if (this.recoveryDisclosure) {
      this.recoveryDisclosure.hidden = this.recovery.hidden;
      this.recoveryDisclosure.open = state.name === "recovery-required";
    }
    const expiration = this.root.querySelector("[data-web-push-expiration]");
    expiration.hidden = true;
    expiration.textContent = "";
    if (state.name === "active" && state.detail?.expiresAtUtc) {
      expiration.hidden = false;
      expiration.textContent = `${ui.text("Validade")}: ${new Intl.DateTimeFormat(ui.language, { dateStyle: "long" }).format(new Date(state.detail.expiresAtUtc))}.`;
    }
  }

  async copySubscriptionId(subscriptionId) {
    if (!/^sub_[A-Za-z0-9_-]{43}$/.test(subscriptionId || "")) return false;
    try {
      if (!this.navigator?.clipboard?.writeText) throw new Error("clipboard-unavailable");
      await this.navigator.clipboard.writeText(subscriptionId);
      this.copyFallback.hidden = true;
      this.copyFeedback.textContent = ui.text("Identificador copiado.");
      return true;
    } catch {
      this.copyValue.value = subscriptionId;
      this.copyFallback.hidden = false;
      this.copyValue.focus();
      this.copyValue.select();
      this.copyFeedback.textContent = ui.text("A cópia automática não está disponível. Copie o identificador exibido manualmente.");
      return false;
    }
  }

  downloadRecovery(bundle) {
    const blob = new Blob([JSON.stringify({ version: 1, ...bundle }, null, 2)], { type: "application/json" });
    const objectUrl = this.url.createObjectURL(blob);
    const link = this.document.createElement("a");
    link.href = objectUrl;
    link.download = "recuperacao-notificacoes.json";
    link.rel = "noopener";
    link.click();
    this.url.revokeObjectURL(objectUrl);
  }
}

