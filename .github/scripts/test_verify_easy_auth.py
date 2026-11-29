"""Regression tests for sanitized Easy Auth verification."""

import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location("verify_easy_auth", Path(__file__).with_name("verify-easy-auth.py"))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class EasyAuthVerificationTests(unittest.TestCase):
    def document(self):
        return {"properties": {
            "platform": {"enabled": True, "runtimeVersion": "~1"},
            "globalValidation": {"requireAuthentication": False, "unauthenticatedClientAction": "AllowAnonymous"},
            "identityProviders": {"azureActiveDirectory": {"enabled": True,
                "registration": {"clientId": "client", "openIdIssuer": "issuer"},
                "validation": {"allowedAudiences": ["audience"]}}},
            "login": {"tokenStore": {"enabled": False}},
        }}

    def test_approved_contract(self):
        MODULE.validate(self.document(), "client", "issuer", "audience")

    def test_each_security_boundary_fails_closed(self):
        mutations = (
            lambda d: d["properties"]["platform"].update(enabled=False),
            lambda d: d["properties"]["globalValidation"].update(requireAuthentication=True),
            lambda d: d["properties"]["identityProviders"]["azureActiveDirectory"]["registration"].update(clientId="other"),
            lambda d: d["properties"]["identityProviders"]["azureActiveDirectory"]["validation"].update(allowedAudiences=["other"]),
            lambda d: d["properties"]["login"]["tokenStore"].update(enabled=True),
        )
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                document = self.document()
                mutate(document)
                with self.assertRaises(ValueError):
                    MODULE.validate(document, "client", "issuer", "audience")


if __name__ == "__main__":
    unittest.main()
