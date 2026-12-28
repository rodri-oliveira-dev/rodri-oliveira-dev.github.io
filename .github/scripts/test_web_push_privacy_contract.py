"""Keep active consent, public notice and operational GO boundaries aligned."""

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.3.0"


class WebPushPrivacyContractTests(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_active_contract_uses_one_version(self):
        config = self.read("assets/js/web-push-config.mjs")
        backend = self.read("backend/notifications-functions/src/Notifications.Functions/Subscriptions/WebPushSubscription.cs")
        fixture = json.loads(self.read(".github/scripts/fixtures/web-push-consent.json"))
        api_contract = self.read("docs/privacy/web-push/api-contract.md")
        notice = self.read("privacidade-web-push/index.html")
        self.assertIn(f'consentVersion: "{VERSION}"', config)
        self.assertIn(f'privacyNoticeVersion: "{VERSION}"', config)
        self.assertIn(f'SupportedConsentVersion = "{VERSION}"', backend)
        self.assertIn(f'SupportedPrivacyNoticeVersion = "{VERSION}"', backend)
        self.assertEqual(VERSION, fixture["consentVersion"])
        self.assertEqual(VERSION, fixture["privacyNoticeVersion"])
        self.assertIn(f'"consentVersion": "{VERSION}"', api_contract)
        self.assertIn(f'"privacyNoticeVersion": "{VERSION}"', api_contract)
        self.assertIn("Versão 1.4.0", notice)
        self.assertTrue((ROOT / f"docs/privacy/web-push/consent/{VERSION}.md").is_file())

    def test_book_consent_has_an_independent_purpose_and_public_notice(self):
        page = self.read("notificacoes/index.html")
        config = self.read("assets/js/web-push-config.mjs")
        notice = self.read("privacidade-web-push/index.html")
        contract = self.read("docs/privacy/web-push/consent/book-1.0.0.md")
        self.assertIn('purposeId: "new-book-editions-pt-br"', config)
        self.assertIn('privacyNoticeVersion: "1.4.0"', config)
        self.assertIn("new-book-editions-pt-br", contract)
        self.assertIn("Você pode revogar cada finalidade", notice)
        self.assertIn('type="checkbox" data-web-push-book-consent>', page)
        self.assertIn('type="checkbox" data-web-push-book-transfer-input>', page)

    def test_manual_test_is_separate_from_editorial_consent(self):
        consent = self.read(f"docs/privacy/web-push/consent/{VERSION}.md")
        adr = self.read("docs/adr/0023-isolar-teste-manual-web-push.md")
        manual = self.read(".github/workflows/web-push-manual-test.yml")
        self.assertIn("Não integra o consentimento dos visitantes", consent)
        self.assertIn("É proibido designar inscrição de terceiro", adr)
        self.assertIn("WEB_PUSH_TEST_SUBSCRIPTION_ID", manual)
        self.assertIn("environment: web-push-notifications-dev", manual)

    def test_historical_version_is_preserved_and_unused(self):
        self.assertTrue((ROOT / "docs/privacy/web-push/consent/1.0.0.md").is_file())
        self.assertIn("sem uso real demonstrado", self.read(f"docs/privacy/web-push/consent/{VERSION}.md"))

    def test_turnstile_roles_and_review_boundaries_are_disclosed(self):
        notice = self.read("privacidade-web-push/index.html")
        inventory = self.read("docs/privacy/web-push/processing-inventory.md")
        review = self.read("docs/privacy/web-push/governance-and-supplier-review.md")
        self.assertIn("turnstile-privacy-policy/", notice)
        self.assertIn("como operadora", notice)
        self.assertIn("como controladora", notice)
        self.assertIn("dpo@cloudflare.com", notice)
        self.assertIn("retenção específica dos sinais Turnstile não foi confirmada", notice)
        self.assertIn("Cloudflare Workers / rede de borda", inventory)
        self.assertIn("Cloudflare Turnstile / Siteverify", inventory)
        self.assertIn("Gate pendente antes da habilitação pública", review)
        self.assertIn("NO-GO", review)

    def test_public_authorization_is_versioned_and_separate_from_runtime_controls(self):
        authorization = self.read(".github/scripts/web-push-authorization.py")
        gate = self.read(".github/workflows/web-push-post-release.yml")
        record = json.loads(self.read("docs/privacy/web-push/operational-go.json"))
        self.assertIsInstance(record["authorized"], bool)
        self.assertIn("owner-authorized-production-with-residual-risks", authorization)
        self.assertTrue(record["authorized"])
        self.assertIn("data-web-push-transfer-consent-input", self.read("notificacoes/index.html"))
        self.assertIn("InternationalTransferConsentGranted", self.read("backend/notifications-functions/src/Notifications.Functions/Subscriptions/WebPushSubscription.cs"))
        self.assertIn("web-push-authorization.py", gate)
        self.assertIn("WEB_PUSH_REAL_PROCESSING_ENABLED", gate)
        self.assertIn("WEB_PUSH_SENDER_ENABLED", gate)


if __name__ == "__main__":
    unittest.main()
