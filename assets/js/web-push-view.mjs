const CONTENT = Object.freeze({
  disabled: ["Notificações indisponíveis", "A ativação e o cancelamento ainda não estão disponíveis."],
  checking: ["Verificando disponibilidade", "Aguarde enquanto verificamos os recursos deste navegador."],
  "install-required": ["Instalação necessária no iPhone ou iPad", "Adicione este site à Tela de Início e abra-o pelo novo ícone antes de ativar notificações."],
  unsupported: ["Notificações não disponíveis", "Este navegador ou contexto não oferece os recursos necessários."],
  inactive: ["Notificações desativadas", "Você decide se quer receber avisos de novos artigos em português."],
  "permission-denied": ["Permissão bloqueada", "As notificações estão bloqueadas nas configurações do navegador. Nenhuma nova solicitação será exibida automaticamente."],
  activating: ["Ativando notificações", "Conclua a solicitação do navegador. Não feche esta página."],
  active: ["Notificações ativadas", "Este navegador pode receber avisos de novos artigos em português até a data informada."],
  "capability-lost": ["Notificações sem suporte neste contexto", "A inscrição ainda pode ser cancelada no serviço, mesmo que este navegador tenha perdido a capacidade local."],
  "canceling-remote": ["Cancelando notificações", "Primeiro estamos revogando a inscrição no serviço."],
  "canceling-local": ["Finalizando cancelamento", "A revogação foi aceita. Agora estamos removendo a inscrição deste navegador."],
  "cancel-pending-remote": ["Cancelamento pendente", "Não foi possível confirmar a revogação no serviço. Seus dados de cancelamento foram preservados para tentar novamente."],
  "cancel-pending-local": ["Revogação concluída", "O serviço não enviará novos avisos, mas este navegador ainda precisa concluir a limpeza local."],
  expired: ["Consentimento expirado", "A inscrição não será renovada automaticamente. Você ainda pode finalizar o cancelamento."],
  "recovery-required": ["Recuperação necessária", "A inscrição local não possui os dados necessários para gerenciamento. Use sua credencial de recuperação ou o canal de contato."],
  error: ["Não foi possível concluir", "Ocorreu uma falha recuperável. Nenhuma reinscrição será feita automaticamente."],
});

const BUSY_STATES = new Set(["checking", "activating", "canceling-remote", "canceling-local"]);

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
    this.recoveryId = root.querySelector("[data-web-push-recovery-id]");
    this.recoveryCapability = root.querySelector("[data-web-push-recovery-capability]");
    this.recoveryButton = root.querySelector("[data-web-push-recover]");
    this.bound = false;
    this.actions = null;
    this.configure(config);
  }

  configure(config = {}) {
    this.availability = config.availability;
    this.root.dataset.availability = config.availabilityDiagnostic || config.availability || "unknown";
    if (config.enabled === true && typeof config.consentText === "string" && typeof config.privacyNoticeUrl === "string") {
      this.consentText.textContent = config.consentText;
      this.privacyLink.href = config.privacyNoticeUrl;
      this.privacyLink.hidden = false;
    }
  }

  bind(actions) {
    this.actions = actions;
    if (this.bound) return;
    this.bound = true;
    this.activateButton?.addEventListener("click", () => this.actions.activate(this.consentInput.checked === true, this.transferConsentInput.checked === true));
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
    this.consentInput?.addEventListener("change", () => {
      this.activateButton.disabled = !(this.consentInput.checked && this.transferConsentInput.checked);
    });
    this.transferConsentInput?.addEventListener("change", () => {
      this.activateButton.disabled = !(this.consentInput.checked && this.transferConsentInput.checked);
    });
  }

  render(state, { recoveryAvailable = false, subscriptionId = null } = {}) {
    let [status, defaultDescription] = CONTENT[state.name] || CONTENT.error;
    if (state.name === "disabled" && this.availability === "unreachable") {
      status = "Serviço temporariamente indisponível";
      defaultDescription = "Não foi possível confirmar a disponibilidade agora. Nenhuma permissão será solicitada; tente novamente mais tarde.";
    }
    const description = state.name === "recovery-required" && state.detail === "retry-recovery"
      ? "Não foi possível confirmar a revogação. Por segurança, informe novamente o identificador e a credencial de recuperação."
      : state.name === "error" && state.detail === "activation-uncertain"
        ? "Houve uma falha de comunicação durante a ativação. Nenhuma nova tentativa será feita automaticamente."
        : defaultDescription;
    this.status.textContent = status;
    this.description.textContent = description;
    this.root.dataset.state = state.name;
    this.root.setAttribute("aria-busy", String(BUSY_STATES.has(state.name)));

    const inactive = state.name === "inactive";
    const cancelable = ["active", "capability-lost", "expired", "cancel-pending-remote"].includes(state.name);
    this.consent.hidden = !inactive;
    this.activateButton.hidden = !inactive;
    if (!inactive) {
      this.consentInput.checked = false;
      this.transferConsentInput.checked = false;
    }
    this.activateButton.disabled = !inactive || !(this.consentInput.checked && this.transferConsentInput.checked);
    this.cancelButton.hidden = !cancelable;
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
      !["cancel-pending-remote", "cancel-pending-local", "error"].includes(state.name);
    this.exportButton.hidden = !recoveryAvailable;
    this.recovery.hidden = !["inactive", "recovery-required"].includes(state.name);
    const expiration = this.root.querySelector("[data-web-push-expiration]");
    expiration.hidden = true;
    expiration.textContent = "";
    if (state.name === "active" && state.detail?.expiresAtUtc) {
      expiration.hidden = false;
      expiration.textContent = `Validade: ${new Intl.DateTimeFormat("pt-BR", { dateStyle: "long" }).format(new Date(state.detail.expiresAtUtc))}.`;
    }
  }

  async copySubscriptionId(subscriptionId) {
    if (!/^sub_[A-Za-z0-9_-]{43}$/.test(subscriptionId || "")) return false;
    try {
      if (!this.navigator?.clipboard?.writeText) throw new Error("clipboard-unavailable");
      await this.navigator.clipboard.writeText(subscriptionId);
      this.copyFallback.hidden = true;
      this.copyFeedback.textContent = "Identificador copiado.";
      return true;
    } catch {
      this.copyValue.value = subscriptionId;
      this.copyFallback.hidden = false;
      this.copyValue.focus();
      this.copyValue.select();
      this.copyFeedback.textContent = "A cópia automática não está disponível. Copie o identificador exibido manualmente.";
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

