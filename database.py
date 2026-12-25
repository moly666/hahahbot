import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).with_name("giftoffers.sqlite3")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS offers (
            code TEXT PRIMARY KEY,
            owner_id INTEGER NOT NULL,
            owner_username TEXT,
            nft_url TEXT NOT NULL,
            nft_title TEXT NOT NULL,
            amount INTEGER NOT NULL,
            currency TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            accepted_by INTEGER,
            created_at TEXT NOT NULL
        )
        """)

def create_offer(data):
    with db() as c:
        c.execute("""INSERT INTO offers
        (code, owner_id, owner_username, nft_url, nft_title, amount, currency,
         expires_at, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)""",
        (data["code"], data["owner_id"], data["owner_username"], data["nft_url"],
         data["nft_title"], data["amount"], data["currency"], data["expires_at"],
         datetime.now(timezone.utc).isoformat()))

def get_offer(code):
    with db() as c:
        row = c.execute("SELECT * FROM offers WHERE code=?", (code,)).fetchone()
        return dict(row) if row else None

def list_offers(owner_id):
    with db() as c:
        rows = c.execute("SELECT * FROM offers WHERE owner_id=? ORDER BY created_at DESC LIMIT 30",
                         (owner_id,)).fetchall()
        return [dict(r) for r in rows]

def accept_offer(code, user_id):
    with db() as c:
        row = c.execute("SELECT * FROM offers WHERE code=?", (code,)).fetchone()
        if not row or row["status"] != "open":
            return False, "Оффер уже недоступен."
        if row["owner_id"] == user_id:
            return False, "Нельзя принять собственный оффер."
        expires = datetime.fromisoformat(row["expires_at"])
        if expires <= datetime.now(timezone.utc):
            c.execute("UPDATE offers SET status='expired' WHERE code=?", (code,))
            return False, "Срок действия оффера истёк."
        c.execute("UPDATE offers SET status='accepted', accepted_by=? WHERE code=? AND status='open'",
                  (user_id, code))
        return c.total_changes > 0, "Оффер отмечен как принятый. Передача подарка и расчёт выполняются отдельно в Telegram."
