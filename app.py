from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import db

BASE = Path(__file__).resolve().parent


class BudgetHandler(BaseHTTPRequestHandler):
    database_path = db.DEFAULT_DB

    def do_GET(self):
        if urlparse(self.path).path != "/":
            self.send_error(404)
            return
        with db.connect(self.database_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        body = f"<h1>Budget Goal Planner</h1><p>Saved transactions: {count}</p>"
        encoded = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, fmt, *args):
        pass


def run():
    db.setup()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), BudgetHandler)
    print("Open http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    run()
