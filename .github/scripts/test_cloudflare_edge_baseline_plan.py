"""Check that the protected baseline gate rejects resource changes."""

import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("check-cloudflare-edge-baseline-plan.py")
SPEC = importlib.util.spec_from_file_location("cloudflare_edge_baseline", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def messages(output_action="create", resource_change=False):
    result = [
        {"type": "version", "ui": "1.0"},
        {"type": "change_summary", "changes": {
            "add": 0, "change": 0, "import": 0, "remove": 0,
            "action_invocation": 0, "action_fail": 0, "operation": "plan",
        }},
        {"type": "outputs", "outputs": {
            "route_pattern": {"action": output_action},
            "route_active_in_configuration": {"action": output_action},
        }},
    ]
    if resource_change:
        result.insert(1, {"type": "planned_change", "change": {"action": "create"}})
    return result


class BaselinePlanGateTests(unittest.TestCase):
    def test_initial_outputs_only(self):
        self.assertTrue(MODULE.baseline_is_safe(messages(), 2))

    def test_unchanged_outputs(self):
        self.assertTrue(MODULE.baseline_is_safe(messages("noop"), 0))

    def test_rejects_resource_change_even_with_zero_summary(self):
        self.assertFalse(MODULE.baseline_is_safe(messages(resource_change=True), 2))

    def test_rejects_other_output_or_unexpected_status(self):
        changed = messages()
        changed[-1]["outputs"]["unexpected"] = {"action": "create"}
        self.assertFalse(MODULE.baseline_is_safe(changed, 2))
        self.assertFalse(MODULE.baseline_is_safe(messages(), 1))

    def test_rejects_import_and_action_invocation(self):
        imported = messages()
        imported[1]["changes"]["import"] = 1
        self.assertFalse(MODULE.baseline_is_safe(imported, 2))
        action = messages()
        action[1]["changes"]["action_invocation"] = 1
        self.assertFalse(MODULE.baseline_is_safe(action, 2))


if __name__ == "__main__":
    unittest.main()
