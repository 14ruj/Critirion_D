import sqlite3
from contextlib import contextmanager
from pathlib import Path

DEFAULT_DB = Path(__file__).with_name("budget.sqlite3")


def connect(db_path=DEFAULT_DB):
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def session(db_path=DEFAULT_DB):
    conn = connect(db_path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def setup(db_path=DEFAULT_DB):
    with session(db_path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL CHECK(kind IN ('income', 'expense'))
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
                entry_date TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                target_cents INTEGER NOT NULL CHECK(target_cents > 0),
                deadline TEXT NOT NULL,
                created_on TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS contributions (
                id INTEGER PRIMARY KEY,
                goal_id INTEGER NOT NULL REFERENCES goals(id) ON DELETE CASCADE,
                amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
                entry_date TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS transaction_dates ON transactions(entry_date);
            CREATE INDEX IF NOT EXISTS contribution_goals ON contributions(goal_id);
        """)
        conn.executemany(
            "INSERT OR IGNORE INTO categories (name, kind) VALUES (?, ?)",
            [("Paycheck", "income"), ("Other income", "income"),
             ("Food", "expense"), ("Rent", "expense"),
             ("Bills", "expense"), ("Transport", "expense"),
             ("Other expense", "expense")]
        )


def get_categories(db_path=DEFAULT_DB):
    with session(db_path) as conn:
        return conn.execute("SELECT * FROM categories ORDER BY kind DESC, name").fetchall()


def get_category(category_id, db_path=DEFAULT_DB):
    with session(db_path) as conn:
        return conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()


def add_transaction(category_id, amount_cents, entry_date, note, db_path=DEFAULT_DB):
    with session(db_path) as conn:
        conn.execute(
            "INSERT INTO transactions (category_id, amount_cents, entry_date, note) VALUES (?, ?, ?, ?)",
            (category_id, amount_cents, entry_date, note)
        )


def recent_transactions(db_path=DEFAULT_DB):
    with session(db_path) as conn:
        return conn.execute("""
            SELECT t.id, t.entry_date, t.amount_cents, t.note, c.name AS category, c.kind
            FROM transactions t JOIN categories c ON c.id = t.category_id
            ORDER BY t.entry_date DESC, t.id DESC LIMIT 30
        """).fetchall()


def add_goal(name, target_cents, deadline, created_on, db_path=DEFAULT_DB):
    with session(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO goals (name, target_cents, deadline, created_on) VALUES (?, ?, ?, ?)",
            (name, target_cents, deadline, created_on)
        )
        return cur.lastrowid


def get_goals(db_path=DEFAULT_DB):
    with session(db_path) as conn:
        return conn.execute("""
            SELECT g.id, g.name, g.target_cents, g.deadline, g.created_on,
                   COALESCE(SUM(c.amount_cents), 0) AS saved_cents
            FROM goals g LEFT JOIN contributions c ON c.goal_id = g.id
            GROUP BY g.id ORDER BY g.deadline, g.id
        """).fetchall()


def get_goal(goal_id, db_path=DEFAULT_DB):
    with session(db_path) as conn:
        return conn.execute("SELECT id FROM goals WHERE id = ?", (goal_id,)).fetchone()


def add_contribution(goal_id, amount_cents, entry_date, db_path=DEFAULT_DB):
    with session(db_path) as conn:
        conn.execute(
            "INSERT INTO contributions (goal_id, amount_cents, entry_date) VALUES (?, ?, ?)",
            (goal_id, amount_cents, entry_date)
        )


def month_totals(month, db_path=DEFAULT_DB):
    with session(db_path) as conn:
        totals = conn.execute("""
            SELECT c.kind, COALESCE(SUM(t.amount_cents), 0) AS amount
            FROM transactions t JOIN categories c ON c.id = t.category_id
            WHERE substr(t.entry_date, 1, 7) = ?
            GROUP BY c.kind
        """, (month,)).fetchall()
    values = {row["kind"]: row["amount"] for row in totals}
    return values.get("income", 0), values.get("expense", 0)


def recent_months(today, db_path=DEFAULT_DB):
    current = today.strftime("%Y-%m")
    with session(db_path) as conn:
        rows = conn.execute("""
            SELECT substr(t.entry_date, 1, 7) AS month,
                SUM(CASE WHEN c.kind = 'income' THEN t.amount_cents ELSE 0 END) AS income,
                SUM(CASE WHEN c.kind = 'expense' THEN t.amount_cents ELSE 0 END) AS expense
            FROM transactions t JOIN categories c ON c.id = t.category_id
            WHERE substr(t.entry_date, 1, 7) < ?
            GROUP BY substr(t.entry_date, 1, 7)
            ORDER BY month DESC LIMIT 3
        """, (current,)).fetchall()
    if not rows:
        # A new user can get a first estimate from the current month.
        with session(db_path) as conn:
            fallback = conn.execute("""
                SELECT substr(t.entry_date, 1, 7) AS month,
                    SUM(CASE WHEN c.kind = 'income' THEN t.amount_cents ELSE 0 END) AS income,
                    SUM(CASE WHEN c.kind = 'expense' THEN t.amount_cents ELSE 0 END) AS expense
                FROM transactions t JOIN categories c ON c.id = t.category_id
                WHERE substr(t.entry_date, 1, 7) = ?
                GROUP BY substr(t.entry_date, 1, 7)
            """, (current,)).fetchone()
        if fallback:
            return [fallback]
    # Put the oldest month first so the most recent month gets the biggest weight.
    return list(reversed(rows))
