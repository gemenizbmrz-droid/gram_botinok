import sqlite3
import random
import string
from datetime import datetime

DB_PATH = "gram.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id     INTEGER PRIMARY KEY,
            name        TEXT NOT NULL,
            username    TEXT DEFAULT '',
            balance     INTEGER DEFAULT 0,
            duel_wins   INTEGER DEFAULT 0,
            duel_losses INTEGER DEFAULT 0,
            last_bonus  TEXT DEFAULT NULL,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS transfers (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            from_id     INTEGER,
            from_name   TEXT,
            to_id       INTEGER,
            to_name     TEXT,
            amount      INTEGER,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS promos (
            code        TEXT PRIMARY KEY,
            amount      INTEGER,
            uses_left   INTEGER,
            total_uses  INTEGER
        )
    """)
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS promo_uses (
            code        TEXT,
            user_id     INTEGER,
            PRIMARY KEY (code, user_id)
        )
    """)
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS kazna (
            chat_id     INTEGER PRIMARY KEY,
            chat_name   TEXT,
            balance     INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()

def init_promos():
    """Создаёт промокоды при первом запуске если их ещё нет."""
    conn = get_conn()
    c = conn.cursor()
    
    existing = c.execute("SELECT COUNT(*) as cnt FROM promos").fetchone()['cnt']
    if existing > 0:
        conn.close()
        return
    
    def gen_code(length=8):
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))
    
    # 100 промокодов по 100,000 GRAM
    for _ in range(100):
        code = gen_code()
        c.execute("INSERT OR IGNORE INTO promos VALUES (?, ?, ?, ?)", (code, 100000, 1, 1))
    
    # 100 промокодов по 1,000,000 GRAM
    for _ in range(100):
        code = gen_code(10)
        c.execute("INSERT OR IGNORE INTO promos VALUES (?, ?, ?, ?)", (code, 1000000, 1, 1))
    
    conn.commit()
    conn.close()
    
    # Сохраняем список промокодов в файл
    conn = get_conn()
    c = conn.cursor()
    all_promos = c.execute("SELECT code, amount FROM promos ORDER BY amount").fetchall()
    conn.close()
    
    with open("promos_list.txt", "w") as f:
        f.write("=== ПРОМОКОДЫ НА 100,000 GRAM ===\n")
        for p in all_promos:
            if p['amount'] == 100000:
                f.write(f"{p['code']}\n")
        f.write("\n=== ПРОМОКОДЫ НА 1,000,000 GRAM ===\n")
        for p in all_promos:
            if p['amount'] == 1000000:
                f.write(f"{p['code']}\n")

# ─── USERS ───────────────────────────────────

def get_user(user_id: int):
    conn = get_conn()
    u = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(u) if u else None

def create_user(user_id: int, name: str, username: str):
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO users (user_id, name, username, balance) VALUES (?, ?, ?, ?)",
        (user_id, name, username, 0)
    )
    conn.commit()
    conn.close()

def add_balance(user_id: int, amount: int):
    conn = get_conn()
    conn.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def transfer(from_id: int, to_id: int, amount: int):
    conn = get_conn()
    conn.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, from_id))
    conn.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, to_id))
    conn.commit()
    conn.close()

def set_last_bonus(user_id: int, iso_time: str):
    conn = get_conn()
    conn.execute("UPDATE users SET last_bonus = ? WHERE user_id = ?", (iso_time, user_id))
    conn.commit()
    conn.close()

def increment_wins(user_id: int):
    conn = get_conn()
    conn.execute("UPDATE users SET duel_wins = duel_wins + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def increment_losses(user_id: int):
    conn = get_conn()
    conn.execute("UPDATE users SET duel_losses = duel_losses + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def get_top(n: int):
    conn = get_conn()
    rows = conn.execute(
        "SELECT name, balance FROM users ORDER BY balance DESC LIMIT ?", (n,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ─── TRANSFERS HISTORY ───────────────────────

def add_history(from_id, from_name, to_id, to_name, amount):
    conn = get_conn()
    conn.execute(
        "INSERT INTO transfers (from_id, from_name, to_id, to_name, amount) VALUES (?,?,?,?,?)",
        (from_id, from_name, to_id, to_name, amount)
    )
    conn.commit()
    conn.close()

def get_history(user_id: int, limit=10):
    conn = get_conn()
    rows = conn.execute(
        """SELECT * FROM transfers WHERE from_id = ? OR to_id = ?
           ORDER BY created_at DESC LIMIT ?""",
        (user_id, user_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ─── PROMOS ──────────────────────────────────

def get_promo(code: str):
    conn = get_conn()
    p = conn.execute("SELECT * FROM promos WHERE code = ?", (code,)).fetchone()
    conn.close()
    return dict(p) if p else None

def promo_used_by(code: str, user_id: int):
    conn = get_conn()
    r = conn.execute(
        "SELECT 1 FROM promo_uses WHERE code = ? AND user_id = ?", (code, user_id)
    ).fetchone()
    conn.close()
    return r is not None

def use_promo(code: str, user_id: int):
    conn = get_conn()
    conn.execute("UPDATE promos SET uses_left = uses_left - 1 WHERE code = ?", (code,))
    conn.execute("INSERT OR IGNORE INTO promo_uses VALUES (?, ?)", (code, user_id))
    conn.commit()
    conn.close()

# ─── KAZNA ───────────────────────────────────

def get_kazna(chat_id: int):
    conn = get_conn()
    k = conn.execute("SELECT * FROM kazna WHERE chat_id = ?", (chat_id,)).fetchone()
    conn.close()
    return dict(k) if k else None

def create_kazna(chat_id: int, chat_name: str):
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO kazna (chat_id, chat_name, balance) VALUES (?, ?, ?)",
        (chat_id, chat_name, 0)
    )
    conn.commit()
    conn.close()

def add_kazna_balance(chat_id: int, amount: int):
    conn = get_conn()
    conn.execute("UPDATE kazna SET balance = balance + ? WHERE chat_id = ?", (amount, chat_id))
    conn.commit()
    conn.close()
