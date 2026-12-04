import tempfile
import unittest
from datetime import date
from pathlib import Path

import db
from planner import contribution_months, make_plan, parse_amount, parse_date


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "test.sqlite3"
        db.setup(self.path)
        self.today = date(2026, 12, 13)

    def tearDown(self):
        self.folder.cleanup()

    def test_amount_to_cents(self):
        self.assertEqual(parse_amount("23.45"), 2345)
        self.assertEqual(parse_amount("0.01"), 1)

    def test_invalid_amounts(self):
        for invalid in ("abc", "-1", "0", "1.001", "NaN", "Infinity", ""):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    parse_amount(invalid)

    def test_date_validation(self):
        self.assertEqual(parse_date("2028-02-29"), date(2028, 2, 29))
        with self.assertRaises(ValueError):
            parse_date("2027-02-29")

    def test_month_count(self):
        self.assertEqual(contribution_months(self.today, date(2027, 7, 1)), 8)
        self.assertEqual(contribution_months(self.today, self.today), 1)
        self.assertEqual(contribution_months(self.today, date(2026, 11, 30)), 0)

    def test_required_monthly_amount_and_contributions(self):
        goal = {"deadline": "2027-07-01", "target_cents": 200000, "saved_cents": 0}
        history = [{"income": 120000, "expense": 85000}]
        plan = make_plan(goal, history, self.today)
        self.assertEqual(plan["required_cents"], 25000)
        self.assertEqual(plan["status"], "Estimated possible")
        goal["saved_cents"] = 40000
        self.assertEqual(make_plan(goal, history, self.today)["required_cents"], 20000)

    def test_shortfall_and_no_history(self):
        goal = {"deadline": "2027-07-01", "target_cents": 200000, "saved_cents": 0}
        self.assertEqual(make_plan(goal, [], self.today)["status"], "Need more history")
        self.assertEqual(make_plan(goal, [{"income": 100000, "expense": 85000}], self.today)["status"], "Estimated shortfall")

    def test_recent_month_has_more_weight(self):
        goal = {"deadline": "2027-02-13", "target_cents": 30000, "saved_cents": 0}
        months = [
            {"income": 100000, "expense": 70000},
            {"income": 100000, "expense": 65000},
            {"income": 100000, "expense": 50000},
        ]
        plan = make_plan(goal, months, self.today)
        # Weighted net (30k + 2 * 35k + 3 * 50k) / 6, then 15% safety cut.
        self.assertEqual(plan["safe_cents"], ((30000 + 2*35000 + 3*50000)//6) * 85 // 100)
        self.assertEqual(plan["status"], "Estimated possible")

    def test_goal_completed(self):
        goal = {"deadline": "2027-07-01", "target_cents": 10000, "saved_cents": 12000}
        plan = make_plan(goal, [], self.today)
        self.assertEqual((plan["required_cents"], plan["progress"], plan["status"]), (0, 100, "Completed"))

    def test_transaction_persistence_and_multi_table_join(self):
        categories = db.get_categories(self.path)
        food = next(x for x in categories if x["name"] == "Food")
        paycheck = next(x for x in categories if x["name"] == "Paycheck")
        db.add_transaction(food["id"], 85000, "2026-11-15", "groceries", self.path)
        db.add_transaction(paycheck["id"], 120000, "2026-11-01", "wages", self.path)
        self.assertEqual(db.month_totals("2026-11", self.path), (120000, 85000))
        self.assertEqual(db.recent_months(self.today, self.path)[0]["income"], 120000)
        self.assertEqual(db.recent_transactions(self.path)[0]["category"], "Food")
        # Use a new connection to prove the entries reached the disk.
        with db.session(self.path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 2)

    def test_savings_contribution_persists(self):
        goal_id = db.add_goal("New laptop", 80000, "2027-05-01", "2026-12-13", self.path)
        db.add_contribution(goal_id, 5000, "2026-12-13", self.path)
        db.add_contribution(goal_id, 7000, "2026-12-13", self.path)
        goal = db.get_goals(self.path)[0]
        self.assertEqual(goal["saved_cents"], 12000)
        self.assertEqual(make_plan(goal, [], self.today)["remaining_cents"], 68000)

    def test_current_month_fallback(self):
        income = next(c for c in db.get_categories(self.path) if c["kind"] == "income")
        db.add_transaction(income["id"], 45000, "2026-12-12", "", self.path)
        result = db.recent_months(self.today, self.path)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["month"], "2026-12")


if __name__ == "__main__":
    unittest.main()
