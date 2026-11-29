import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.1.0"


class WebPushPrivacyContractTests(unittest.TestCase):
    def read(self, relative_path: str) -> str:
        return (ROOT / relative_path).read_text(encoding="utf-8")

    def test_active_contract_uses_one_version(self):
        config = self.read("assets/js/web-push-config.mjs")
        backend = self.read(
            "backend/notifications-functions/src/Notifications.Functions/Subscriptions/WebPushSubscription.cs"
        )
        fixture = json.loads(
            self.read(".github/scripts/fixtures/web-push-consent.json")
        )
        api_contract = self.read("docs/privacy/web-push/api-contract.md")
        homepage = self.read("index.html")

        self.assertIn(f'consentVersion: "{VERSION}"', config)
        self.assertIn(f'privacyNoticeVersion: "{VERSION}"', config)
        self.assertIn(f'SupportedConsentVersion = "{VERSION}"', backend)
        self.assertIn(f'SupportedPrivacyNoticeVersion = "{VERSION}"', backend)
        self.assertEqual(VERSION, fixture["consentVersion"])
        self.assertEqual(VERSION, fixture["privacyNoticeVersion"])
        self.assertIn(f'"consentVersion": "{VERSION}"', api_contract)
        self.assertIn(f'"privacyNoticeVersion": "{VERSION}"', api_contract)
        self.assertIn(f"Versão {VERSION}", homepage)
        self.assertTrue((ROOT / f"docs/privacy/web-push/consent/{VERSION}.md").is_file())

    def test_manual_test_does_not_expand_editorial_consent(self):
        consent = self.read(f"docs/privacy/web-push/consent/{VERSION}.md")
        notice = self.read("docs/privacy/web-push/privacy-notice-draft.md")
        adr = self.read("docs/adr/0023-isolar-teste-manual-web-push.md")
        runbook = self.read("docs/privacy/web-push/manual-test-runbook.md")

        for text in (consent, notice, adr, runbook):
            self.assertRegex(text, re.compile(r"própri[oa] controlador", re.IGNORECASE))
        self.assertIn("Não integra o consentimento dos visitantes", consent)
        self.assertIn("não será interpretado como autorização para esse teste", notice)
        self.assertIn("É proibido designar inscrição de terceiro", adr)
        self.assertIn("é proibido copiar, consultar ou designar o ID de terceiro", runbook)

    def test_historical_version_is_preserved_and_marked_unused(self):
        legacy = ROOT / "docs/privacy/web-push/consent/1.0.0.md"
        current = self.read(f"docs/privacy/web-push/consent/{VERSION}.md")
        self.assertTrue(legacy.is_file())
        self.assertIn("nunca usado em inscrição real", current)

    def test_public_launch_requires_versioned_operational_attestation(self):
        workflow = self.read(".github/workflows/deploy-pages.yml")
        gate = self.read(".github/scripts/web-push-release.py")
        checklist = self.read("docs/privacy/web-push/public-launch-checklist.md")
        skill = self.read(".github/skills/portfolio-ci-automation/SKILL.md")

        for text in (workflow, gate, checklist, skill):
            self.assertIn("PRE-LAUNCH-VALIDATIONS-CONFIRMED", text)
        self.assertIn("WEB_PUSH_PRELAUNCH_VALIDATION_CONFIRMATION", workflow)
        self.assertIn("#155, #156 e #167", checklist)
        self.assertIn("Janela 2", checklist)
        self.assertIn("AzureWebJobs.register-subscription.Disabled=true", checklist)
        self.assertIn("no teste manual", checklist)
        self.assertIn("no fluxo editorial", checklist)


if __name__ == "__main__":
    unittest.main()
