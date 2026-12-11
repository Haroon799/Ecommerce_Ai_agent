"""Automated unittest suite for all 18 e-commerce conversation scenarios & Smart Cart Offers."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.call_manager import CallManager
from backend.db import Database
from tests.scenario_runner import run_all_scenarios


class EcommerceVoiceAgentTestSuite(unittest.TestCase):
    def test_all_18_ecommerce_scenarios(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(db_path=Path(tmp) / "test_ecommerce_agent.db")
            manager = CallManager(db)
            summary = run_all_scenarios(manager)
            self.assertEqual(summary["total"], 18)
            failures = [r for r in summary["results"] if not r["passed"]]
            self.assertEqual(failures, [], f"Failed scenarios: {failures}")

            analytics = db.get_analytics()
            self.assertEqual(analytics["total_calls"], 18)
            self.assertGreaterEqual(analytics["failed_calls"], 2)
            self.assertGreaterEqual(analytics["language_breakdown"]["multilingual_switched"], 2)

            csv_text = db.export_calls_csv()
            self.assertIn("Call ID,Direction,Phone", csv_text)
            self.assertIn("Smartphones & Laptops", csv_text)

            sample = manager.start_call("inbound", "+91-9999977777", "en")
            updated = manager.process_customer_turn(sample["id"], "My name is Arun, I want a laptop for 55000.")
            self.assertEqual(updated["sentiment"], "receptive")
            self.assertIsNotNone(updated.get("ecommerce_offer"))
            self.assertEqual(updated["ecommerce_offer"]["promo_code"], "TECH10")


if __name__ == "__main__":
    unittest.main(verbosity=2)
