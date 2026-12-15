"""Tests for sap-aws-toolkit."""

import json
import tempfile
import unittest
from pathlib import Path

from sap_aws_toolkit.checklist import build_checklist
from sap_aws_toolkit.cli import main
from sap_aws_toolkit.estimate import (
    estimate_instances,
    estimate_storage,
    load_price_overrides,
    render_estimate,
)
from sap_aws_toolkit.plan import LandscapeRequest, build_plan
from sap_aws_toolkit.sizing import (
    recommend_storage,
    recommend_tiers,
    saps_from_users,
)


class SizingTests(unittest.TestCase):
    def test_bigger_saps_gets_bigger_instances(self):
        small = recommend_tiers(5_000)
        large = recommend_tiers(100_000)
        self.assertLess(small[1].memory_gib, large[1].memory_gib)

    def test_invalid_saps_rejected(self):
        with self.assertRaises(ValueError):
            recommend_tiers(0)

    def test_users_to_saps(self):
        self.assertEqual(saps_from_users(100), 12_000)
        with self.assertRaises(ValueError):
            saps_from_users(0)

    def test_storage_layout(self):
        volumes = recommend_storage(256)
        mounts = [v.mount for v in volumes]
        self.assertIn("/hana/data", mounts)
        self.assertIn("/hana/log", mounts)
        data = next(v for v in volumes if v.mount == "/hana/data")
        self.assertGreaterEqual(data.size_gib, 256)


class PlanTests(unittest.TestCase):
    def test_plan_contains_key_sections(self):
        plan = build_plan(
            LandscapeRequest(systems=["DEV", "PRD"], saps=40_000, ha=True, dr=True)
        )
        for heading in ["## Compute", "## Storage", "## Network",
                        "## High availability", "## Backup", "## Operations"]:
            self.assertIn(heading, plan)
        self.assertIn("Quick Sizer", plan)

    def test_plan_from_users_and_no_ha(self):
        plan = build_plan(LandscapeRequest(users=200, ha=False))
        self.assertIn("No HA requested", plan)
        self.assertIn("estimated from 200 users", plan)

    def test_plan_requires_sizing(self):
        with self.assertRaises(ValueError):
            build_plan(LandscapeRequest())


class ChecklistTests(unittest.TestCase):
    def test_checklist_sections(self):
        text = build_checklist()
        for section in ["Networking", "Security", "Performance",
                        "Backup and restore", "Cutover"]:
            self.assertIn(section, text)
        self.assertIn("- [ ]", text)


class EstimateTests(unittest.TestCase):
    def test_instance_estimate_math(self):
        items = estimate_instances(["m6i.xlarge", "m6i.xlarge"])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].quantity, 2)
        self.assertAlmostEqual(items[0].monthly_usd, 0.192 * 730 * 2, places=2)

    def test_unknown_instance_rejected(self):
        with self.assertRaises(ValueError):
            estimate_instances(["nope.99xlarge"])

    def test_price_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prices.json"
            path.write_text(json.dumps({"custom.1": 1.0}))
            overrides = load_price_overrides(path)
        items = estimate_instances(["custom.1"], overrides)
        self.assertEqual(items[0].monthly_usd, 730.0)

    def test_storage_and_render(self):
        items = estimate_storage([("gp3", 100), ("io2", 200)])
        text = render_estimate(items)
        self.assertIn("Total", text)
        self.assertIn("Illustrative prices", text)


class CliTests(unittest.TestCase):
    def test_cli_plan_to_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "plan.md"
            rc = main(["plan", "--saps", "30000", "-o", str(out)])
            self.assertEqual(rc, 0)
            self.assertIn("Architecture Plan", out.read_text())

    def test_cli_estimate_and_checklist(self):
        self.assertEqual(main(["estimate", "--saps", "30000"]), 0)
        self.assertEqual(main(["checklist"]), 0)

    def test_cli_bad_input_returns_2(self):
        self.assertEqual(
            main(["estimate", "--instances", "bogus.type"]), 2
        )


if __name__ == "__main__":
    unittest.main()
