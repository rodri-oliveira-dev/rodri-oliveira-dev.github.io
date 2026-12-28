const CANONICAL_SITE_ORIGIN = "https://rodrioliveira.com";
const LEGACY_SITE_ORIGIN = "https://rodri-oliveira-dev.github.io";

export const privacyNoticeUrlForOrigin = (origin) =>
  origin === CANONICAL_SITE_ORIGIN || origin === LEGACY_SITE_ORIGIN
    ? origin + "/privacidade-web-push/"
    : null;

export const BOOK_PUSH_CONSENT = Object.freeze({
  purposeId: "new-book-editions-pt-br",
  consentVersion: "1.0.0",
  privacyNoticeVersion: "1.4.0",
  internationalTransferConsentGranted: true,
  clickVersion: 1,
});

export const WEB_PUSH_CONFIG = Object.freeze({
  enabled: false,
  locale: "pt-BR",
  purposeId: "new-articles-pt-br",
  consentVersion: "1.3.0",
  privacyNoticeVersion: "1.3.0",
  consentText: "Receba notificações quando novos artigos em português forem publicados. Não é necessário criar uma conta. A verificação de segurança da Cloudflare será carregada após sua escolha. Você poderá cancelar sua inscrição a qualquer momento.",
  privacyNoticeUrl: privacyNoticeUrlForOrigin(globalThis.location?.origin),
  apiBaseUrl: "/api/",
  // Public Site Key of the existing production widget; the secret stays in the Worker.
  turnstileSiteKey: "0x4AAAAAAGpSUH8hMway6tOe",
  vapidPublicKey: null,
});

