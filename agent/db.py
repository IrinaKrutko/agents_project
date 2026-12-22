import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "shop.db"
SQL_PATH = Path(__file__).resolve().parent.parent / "data" / "shop.sql"


def get_connection() -> sqlite3.Connection:
    """Открывает соединение с shop.db. Если базы нет — создаёт из shop.sql."""
    if not DB_PATH.exists():
        conn = sqlite3.connect(DB_PATH)
        conn.executescript(SQL_PATH.read_text(encoding="utf-8"))
        conn.commit()
        conn.close()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
