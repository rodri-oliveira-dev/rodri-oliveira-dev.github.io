import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("tag_retention", Path(__file__).with_name("tag-retention.py"))
retention = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retention)


def refs(*names):
    return {name: {"oid": name, "commit": name, "reachable": True} for name in names}


class RetentionTests(unittest.TestCase):
    def test_semver_order(self):
        plan = retention.choose(refs("1.5.2", "1.5.9", "1.5.10", "1.13.4"), set(), set(), set(), 2)
        self.assertEqual(plan["delete"], ["1.5.2", "1.5.9"])
        self.assertEqual(plan["retained_legacy"], ["1.5.10"])

    def test_release_pin_deploy_unknown_unmerged_and_modern(self):
        tags = refs("1.0.0", "1.5.1", "1.5.2", "1.5.3", "1.5.4", "1.5.5", "1.8.0", "custom")
        tags["1.5.4"]["reachable"] = False
        plan = retention.choose(tags, {"1.0.0"}, {"1.5.1"}, {"1.5.2"}, 6)
        self.assertEqual(plan["delete"], ["1.5.3", "1.5.5"])

    def test_annotated_and_lightweight_deployment_tags(self):
        tags = refs("1.5.1", "1.5.2", "1.5.3", "1.8.0")
        tags["1.5.1"] = {"oid": "annotated-object", "commit": "deployment-sha", "reachable": True}
        plan = retention.choose(tags, set(), set(), {"deployment-sha", "1.5.2"}, 3)
        self.assertEqual(plan["delete"], ["1.5.3"])
        self.assertIn("1.5.1", plan["protected"])
        self.assertIn("1.5.2", plan["protected"])

    def test_draft_inventory_requires_confirmed_push_access(self):
        for result in ("false", "null", ""):
            with self.subTest(result=result), patch.object(retention, "api", return_value=result) as api:
                with self.assertRaisesRegex(RuntimeError, "draft release visibility"):
                    retention.release_tags()
                api.assert_called_once_with("", "--jq", ".permissions.push == true")

    def test_draft_and_published_release_tags_are_preserved(self):
        with patch.object(retention, "api", side_effect=["true", "1.5.1\n1.5.2"]) as api:
            releases = retention.release_tags()
        api.assert_called_with("releases?per_page=100", "--paginate", "--jq", ".[].tag_name")
        plan = retention.choose(refs("1.5.1", "1.5.2", "1.5.3", "1.8.0"), releases, set(), set(), 3)
        self.assertEqual(plan["delete"], ["1.5.3"])

    def test_over_limit_protected_fails_closed(self):
        with self.assertRaises(RuntimeError):
            retention.choose(refs("1.8.0", "1.9.0"), set(), set(), set(), 1)

    def test_latest_never_deleted_even_without_modern_tags(self):
        plan = retention.choose(refs("1.5.1", "1.5.2"), set(), set(), set(), 1)
        self.assertEqual(plan["delete"], ["1.5.1"])

    def test_noop_at_or_below_limit(self):
        self.assertEqual(retention.choose(refs("1.5.1", "1.8.0"), set(), set(), set())["delete"], [])

    def test_exact_sixty_with_historical_distribution(self):
        tags = refs("1.0.0", *[f"1.5.{n}" for n in range(39)],
                    *[f"1.6.{n}" for n in range(40)], *[f"1.7.{n}" for n in range(24)],
                    *[f"1.8.{n}" for n in range(9)], "1.9.0", "1.9.1", "1.9.2",
                    "1.10.0", "1.11.0", "1.12.0", *[f"1.13.{n}" for n in range(5)])
        releases = {"1.0.0", "1.5.0", "1.5.2", "1.5.7", "1.6.0", "1.7.0",
                    "1.7.21", "1.7.22", "1.7.23"} | {n for n in tags if retention.version(n) >= (1, 8, 0)}
        plan = retention.choose(tags, releases, set(), set())
        self.assertEqual(len(tags), 124)
        self.assertEqual(len(plan["delete"]), 64)
        self.assertEqual(plan["delete"][-1], "1.6.28")
        self.assertFalse(releases.intersection(plan["delete"]))


if __name__ == "__main__":
    unittest.main()
