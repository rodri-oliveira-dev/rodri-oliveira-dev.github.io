"""Check fail-closed handling of private Cloudflare Route inventories."""

import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("check-cloudflare-edge-route-inventory.py")
SPEC = importlib.util.spec_from_file_location("cloudflare_edge_route_inventory", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RouteInventoryTests(unittest.TestCase):
    def test_accepts_successful_empty_inventory(self):
        self.assertTrue(MODULE.inventory_is_clear({"success": True, "result": []}))

    def test_requires_private_review_for_any_existing_route(self):
        self.assertFalse(MODULE.inventory_is_clear({
            "success": True, "result": [{"pattern": "unrelated.example/*"}],
        }))

    def test_rejects_errors_and_invalid_shape(self):
        self.assertFalse(MODULE.inventory_is_clear({"success": False, "result": []}))
        self.assertFalse(MODULE.inventory_is_clear({"success": True, "result": {}}))
        self.assertFalse(MODULE.inventory_is_clear([]))


if __name__ == "__main__":
    unittest.main()
