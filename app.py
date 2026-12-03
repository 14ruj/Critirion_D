from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse
import os
import re
import sqlite3

import db
from planner import parse_amount, parse_date
from views import render_home

BASE = Path(__file__).resolve().parent


def make_handler(database_path, clock=date.today):
    class BudgetHandler(BaseHTTPRequestHandler):
        def send_page(self, text, code=200, kind="text/html; charset=utf-8"):
            data = text.encode("utf-8") if isinstance(text, str) else text
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def redirect(self, message, error=False):
            key = "error" if error else "ok"
            self.send_response(303)
            self.send_header("Location", f"/?{key}={quote(message)}")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            path = urlparse(self.path)
            if path.path == "/styles.css":
                data = (BASE / "static" / "styles.css").read_bytes()
                self.send_page(data, kind="text/css; charset=utf-8")
                return
            if path.path != "/":
                self.send_error(404, "Page not found")
                return
            query = parse_qs(path.query)
            is_error = "error" in query
            message = query.get("error" if is_error else "ok", [""])[0][:180]
            self.send_page(render_home(database_path, clock(), message, is_error))

        def do_POST(self):
            count = int(self.headers.get("Content-Length", "0"))
            if count <= 0 or count > 8192:
                self.send_error(413, "Invalid form size")
                return
            body = self.rfile.read(count).decode("utf-8", errors="replace")
            data = parse_qs(body, keep_blank_values=True)

            def field(key):
                return data.get(key, [""])[0].strip()

            try:
                path = urlparse(self.path).path
                if path == "/transactions":
                    category_id = int(field("category_id"))
                    if db.get_category(category_id, database_path) is None:
                        raise ValueError("Choose an existing category")
                    amount = parse_amount(field("amount"))
                    when = parse_date(field("entry_date"))
                    if when > clock():
                        raise ValueError("Transaction date cannot be in the future")
                    note = field("note")
                    if len(note) > 100:
                        raise ValueError("Note is too long")
                    db.add_transaction(category_id, amount, when.isoformat(), note, database_path)
                    self.redirect("Transaction saved")
                elif path == "/goals":
                    name = field("name")
                    if not name or len(name) > 80:
                        raise ValueError("Goal name must contain 1 to 80 characters")
                    target = parse_amount(field("target"))
                    deadline = parse_date(field("deadline"))
                    if deadline < clock():
                        raise ValueError("Goal deadline cannot be in the past")
                    db.add_goal(name, target, deadline.isoformat(), clock().isoformat(), database_path)
                    self.redirect("Savings goal created")
                elif re.fullmatch(r"/goals/\d+/contributions", path):
                    goal_id = int(path.split("/")[2])
                    if db.get_goal(goal_id, database_path) is None:
                        raise ValueError("Savings goal not found")
                    amount = parse_amount(field("amount"))
                    db.add_contribution(goal_id, amount, clock().isoformat(), database_path)
                    self.redirect("Savings contribution added")
                else:
                    self.send_error(404, "Page not found")
            except (ValueError, sqlite3.IntegrityError) as exc:
                self.redirect(str(exc), error=True)

        def log_message(self, fmt, *args):
            pass

    return BudgetHandler


def run():
    database_path = Path(os.environ.get("BUDGET_DB", str(db.DEFAULT_DB)))
    db.setup(database_path)
    server = ThreadingHTTPServer(("127.0.0.1", 8000), make_handler(database_path))
    print("Open http://127.0.0.1:8000 in your browser")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
