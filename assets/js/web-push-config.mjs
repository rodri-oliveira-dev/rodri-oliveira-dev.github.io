const LEGACY_SITE_ORIGIN = "https://rodri-oliveira-dev.github.io";
const MIGRATION_SITE_ORIGIN = "https://rodrioliveira.com";

export const privacyNoticeUrlForOrigin = (origin) =>
  (origin === LEGACY_SITE_ORIGIN || origin === MIGRATION_SITE_ORIGIN
    ? origin : LEGACY_SITE_ORIGIN) + "/privacidade-web-push/";

export const WEB_PUSH_CONFIG = Object.freeze({
  enabled: false,
  locale: "pt-BR",
  purposeId: "new-articles-pt-br",
  consentVersion: "1.2.0",
  privacyNoticeVersion: "1.2.0",
  consentText: "Receba notificações quando novos artigos em português forem publicados. Não é necessário criar uma conta. Você poderá cancelar sua inscrição a qualquer momento.",
  privacyNoticeUrl: privacyNoticeUrlForOrigin(globalThis.location?.origin),
  apiBaseUrl: "https://func-portpush-dev-1350159615.azurewebsites.net/api/",
  vapidPublicKey: null,
});

