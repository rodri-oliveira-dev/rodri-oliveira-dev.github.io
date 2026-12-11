"""Test the one-Route Terraform plan allowlist."""

import copy
import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("check-cloudflare-edge-route-plan.py")
SPEC = importlib.util.spec_from_file_location("cloudflare_edge_route_plan", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
ZONE = "a" * 32


def candidate():
    return {
        "complete": True, "errored": False, "applyable": True,
        "resource_changes": [{
            "address": MODULE.ROUTE_ADDRESS, "mode": "managed",
            "type": "cloudflare_workers_route",
            "change": {"actions": ["create"], "after": {
                "pattern": MODULE.ROUTE_PATTERN, "script": MODULE.ROUTE_SCRIPT,
                "zone_id": ZONE,
            }},
        }],
        "output_changes": {
            "route_pattern": {"actions": ["create"]},
            "route_active_in_configuration": {"actions": ["create"]},
        },
    }


class RoutePlanTests(unittest.TestCase):
    def test_accepts_exact_single_route_creation(self):
        self.assertTrue(MODULE.route_plan_is_safe(candidate(), ZONE))

    def test_rejects_destroy_import_and_move(self):
        for field, value in (("actions", ["delete"]), ("importing", {})):
            plan = copy.deepcopy(candidate())
            plan["resource_changes"][0]["change"][field] = value
            self.assertFalse(MODULE.route_plan_is_safe(plan, ZONE))
        plan = candidate()
        plan["resource_changes"][0]["previous_address"] = "old.route"
        self.assertFalse(MODULE.route_plan_is_safe(plan, ZONE))

    def test_rejects_other_route_or_additional_resource(self):
        plan = candidate()
        plan["resource_changes"][0]["change"]["after"]["script"] = "other"
        self.assertFalse(MODULE.route_plan_is_safe(plan, ZONE))
        plan = candidate()
        plan["resource_changes"].append(copy.deepcopy(plan["resource_changes"][0]))
        self.assertFalse(MODULE.route_plan_is_safe(plan, ZONE))

    def test_rejects_drift_and_unexpected_output(self):
        plan = candidate()
        plan["resource_drift"] = [{}]
        self.assertFalse(MODULE.route_plan_is_safe(plan, ZONE))
        plan = candidate()
        plan["output_changes"]["other"] = {"actions": ["create"]}
        self.assertFalse(MODULE.route_plan_is_safe(plan, ZONE))

    def test_rejects_incomplete_plan(self):
        plan = candidate()
        plan["complete"] = False
        self.assertFalse(MODULE.route_plan_is_safe(plan, ZONE))


if __name__ == "__main__":
    unittest.main()
