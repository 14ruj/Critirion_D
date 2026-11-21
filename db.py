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
