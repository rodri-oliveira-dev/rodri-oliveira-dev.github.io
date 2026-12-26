import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).with_name("check-information-disclosure.py")
SPEC = importlib.util.spec_from_file_location("disclosure", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class InformationDisclosureTests(unittest.TestCase):
    def test_simulated_credential_is_detected(self):
        token = "ghp_" + "A" * 36
        result = MODULE.findings("docs/example.md", "token: " + token)
        self.assertEqual(result, [("docs/example.md", 1, "github-token")])
        self.assertNotIn(token, str(result))

    def test_simulated_storage_key_is_detected(self):
        key = "AccountKey=" + "A" * 24 + "=="
        result = MODULE.findings("infra/terraform/backend.hcl.example", key)
        self.assertEqual(result[0][2], "azure-account-key")
        self.assertNotIn(key, str(result))

    def test_operational_details_are_detected(self):
        result = MODULE.findings("docs/example.md", "RG: rg-portfolio-push-demo\nActualCost BRL 12,34")
        self.assertEqual([row[2] for row in result], ["cloud-resource", "actual-cost"])

    def test_project_skills_are_scanned_for_credentials_and_operational_details(self):
        content = "token: ghp_" + "A" * 36 + "\nActualCost BRL 12,34"
        for path in (
            ".agents/skills/portfolio-seo-sitemap/SKILL.md",
            ".agents/skills/technical-article-localization/references/example.md",
            ".agents/skills/azure-functions-project/SKILL.md",
        ):
            with self.subTest(path=path):
                self.assertEqual(MODULE.findings(path, content), [
                    (path, 1, "github-token"), (path, 2, "actual-cost"),
                ])
        path = ".agents/skills/portfolio-example/scripts/helper.py"
        self.assertEqual(MODULE.findings(path, content), [(path, 1, "github-token")])

    def test_reviewed_upstream_skill_files_are_exempt(self):
        content = "token: ghp_" + "A" * 36 + "\nActualCost BRL 12,34"
        for path in (
            ".agents/skills/azure-functions/SKILL.md",
            ".agents/skills/entra-app-registration/references/example.md",
        ):
            with self.subTest(path=path):
                self.assertEqual(MODULE.findings(path, content), [])

    def test_edge_operational_identity_is_internal_in_docs(self):
        identifier = "portfolio-web-push-gateway-production"
        finding = MODULE.findings("docs/adr/example.md", "Worker: " + identifier)
        self.assertEqual(finding, [("docs/adr/example.md", 1, "edge-operational-id")])
        self.assertEqual(MODULE.findings("docs/specs/example.md", "<EDGE_WORKER_NAME>"), [])
        self.assertEqual(MODULE.findings("edge/cloudflare-worker/wrangler.jsonc", identifier), [])

    def test_placeholders_and_public_data_are_accepted(self):
        content = (
            "RG: <WORKLOAD_RESOURCE_GROUP>\n"
            "subscription: <AZURE_SUBSCRIPTION_ID>\n"
            "Contact: owner@example.test\n"
            "API: https://example.test/api/subscriptions\n"
            "Public URL: https://rodrioliveira.com/"
        )
        self.assertEqual(MODULE.findings("docs/example.md", content), [])

    def test_uuid_and_public_azure_url_are_not_secrets(self):
        content = (
            "Example ID: 00000000-0000-0000-0000-000000000000\n"
            "Documentation: https://learn.microsoft.com/azure/"
        )
        self.assertEqual(MODULE.findings("docs/example.md", content), [])

    def test_no_value_in_cli_message(self):
        token = "ghp_" + "B" * 36
        finding = MODULE.findings("docs/example.md", token)[0]
        message = f"{finding[0]}:{finding[1]}: information disclosure rule {finding[2]}"
        self.assertNotIn(token, message)


if __name__ == "__main__":
    unittest.main()
