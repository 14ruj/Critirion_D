import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).with_name("budget.sqlite3")


def connect(db_path=DEFAULT_DB):
    connection = sqlite3.connect(str(db_path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def setup(db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL CHECK(kind IN ('income','expense'))
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
                entry_date TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT ''
            );
        """)
        conn.executemany(
            "INSERT OR IGNORE INTO categories (name, kind) VALUES (?, ?)",
            [
                ("Paycheck", "income"), ("Other income", "income"),
                ("Food", "expense"), ("Rent", "expense"),
                ("Bills", "expense"), ("Transport", "expense"),
                ("Other expense", "expense")
            ]
        )


def get_categories(db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        return conn.execute("SELECT * FROM categories ORDER BY kind DESC, name").fetchall()


def add_transaction(category_id, amount_cents, entry_date, note, db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO transactions (category_id, amount_cents, entry_date, note) VALUES (?, ?, ?, ?)",
            (category_id, amount_cents, entry_date, note)
        )


def recent_transactions(db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        return conn.execute("""
            SELECT t.id, t.entry_date, t.amount_cents, t.note, c.name AS category, c.kind
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            ORDER BY t.entry_date DESC, t.id DESC LIMIT 30
        """).fetchall()


def get_category(category_id, db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        return conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()


def setup_goals(db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                target_cents INTEGER NOT NULL CHECK(target_cents > 0),
                deadline TEXT NOT NULL,
                created_on TEXT NOT NULL
            );
        """)


def add_goal(name, target_cents, deadline, created_on, db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO goals (name, target_cents, deadline, created_on) VALUES (?, ?, ?, ?)",
            (name, target_cents, deadline, created_on)
        )


def get_goals(db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        return conn.execute("SELECT * FROM goals ORDER BY deadline, id").fetchall()


def setup_contributions(db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS contributions (
                id INTEGER PRIMARY KEY,
                goal_id INTEGER NOT NULL REFERENCES goals(id) ON DELETE CASCADE,
                amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
                entry_date TEXT NOT NULL
            );
        """)


def add_contribution(goal_id, amount_cents, entry_date, db_path=DEFAULT_DB):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO contributions (goal_id, amount_cents, entry_date) VALUES (?, ?, ?)",
            (goal_id, amount_cents, entry_date)
        )
