import tempfile
import threading
import unittest
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import db
from app import make_handler


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "test.sqlite3"
        db.setup(self.path)
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), make_handler(self.path, clock=lambda: date(2026, 12, 13))
        )
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.folder.cleanup()

    def get_page(self):
        with urlopen(self.base + "/", timeout=5) as res:
            return res.read().decode("utf-8")

    def post(self, path, values):
        req = Request(self.base + path, urlencode(values).encode(), method="POST")
        with urlopen(req, timeout=5) as res:
            return res.read().decode("utf-8")

    def test_web_page_loads(self):
        page = self.get_page()
        self.assertIn("Plan for what matters", page)
        self.assertIn("Create savings goal", page)
        with urlopen(self.base + "/styles.css", timeout=5) as res:
            self.assertIn(b"background", res.read())

    def test_full_ui_to_sqlite_to_plan(self):
        categories = db.get_categories(self.path)
        income = next(c["id"] for c in categories if c["name"] == "Paycheck")
        food = next(c["id"] for c in categories if c["name"] == "Food")
        self.post("/transactions", {"category_id": income, "amount": "1200", "entry_date": "2026-11-10", "note": "salary"})
        self.post("/transactions", {"category_id": food, "amount": "850", "entry_date": "2026-11-11", "note": "food"})
        self.post("/goals", {"name": "Emergency fund", "target": "2000", "deadline": "2027-07-01"})
        page = self.get_page()
        self.assertIn("Emergency fund", page)
        self.assertIn("$250.00", page)
        self.assertIn("Estimated possible", page)
        self.assertIn("$297.50", page)
        self.post("/goals/1/contributions", {"amount": "400"})
        page = self.get_page()
        self.assertIn("$400.00", page)
        self.assertIn("$200.00", page)
        # Open SQLite again: values are saved independently of the live HTTP server.
        with db.session(self.path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT SUM(amount_cents) FROM contributions").fetchone()[0], 40000)

    def test_invalid_forms_do_not_save(self):
        food = next(c["id"] for c in db.get_categories(self.path) if c["name"] == "Food")
        self.assertIn("Use no more than two decimal places", self.post("/transactions", {"category_id": food, "amount": "3.141", "entry_date": "2026-12-13"}))
        self.assertIn("cannot be in the past", self.post("/goals", {"name": "Bad goal", "target": "100", "deadline": "2026-01-01"}))
        self.assertIn("Savings goal not found", self.post("/goals/999/contributions", {"amount": "50"}))
        with db.session(self.path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM goals").fetchone()[0], 0)

    def test_xss_user_text_is_escaped(self):
        self.post("/goals", {"name": "<script>alert(1)</script>", "target": "100", "deadline": "2027-05-01"})
        page = self.get_page()
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)


if __name__ == "__main__":
    unittest.main()
