# db.py
import sqlite3
import bcrypt
from pathlib import Path

DB_PATH = Path(__file__).parent / "mail.db"


def init_db():
    """Creates new tables"""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        # Tabella utenti
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                pwd_hash BLOB NOT NULL
            );
        """)
        # Tabella email
        cur.execute("""
            CREATE TABLE IF NOT EXISTS mails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                sender TEXT NOT NULL,
                subject TEXT,
                data BLOB NOT NULL,
                received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
        """)
        conn.commit()


def create_user(username: str, password: str):
    """Creates a new user"""
    if is_user(username):
        # Skip existing
        return

    pwd_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO users (username, pwd_hash) VALUES (?, ?)", (username, pwd_hash), )
        conn.commit()


def user_pwd(username: str, password: str):
    """Changes a password"""
    pwd_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET pwd_hash=? WHERE username=?", (pwd_hash, username))
        conn.commit()


def verify_user(username: str, password: str) -> bool:
    """Verifies the existance and the validity of the password of a user"""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT pwd_hash FROM users WHERE username=?", (username,))
        row = cur.fetchone()
        if row is None:
            return False
        stored_hash = row[0]
        return bcrypt.checkpw(password.encode(), stored_hash)


def is_user(username: str) -> bool:
    """Verifies the existance of a user"""
    return get_user_id(username) > 0


def get_user_id(username: str) -> int:
    """Returns the id of a user"""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM users WHERE username=?", (username,))
        row = cur.fetchone()
        return int(row[0]) if row else 0


def store_mail(user_id: int, sender: str, subject: str, raw_data: bytes):
    """Saves a mail"""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO mails (user_id, sender, subject, data) VALUES (?, ?, ?, ?)",
                    (user_id, sender, subject, raw_data))
        conn.commit()
    return


def stat_mails(user_id: int) -> tuple[int, int]:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT count(id), sum(length(data)) FROM mails WHERE user_id=?", (user_id,))
        return cur.fetchone()


def list_mails(user_id: int) -> list[tuple[int, int]]:
    """Returns a list of tuple (id, len(data))"""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, LENGTH(data) FROM mails WHERE user_id=? ORDER BY received_at DESC", (user_id,))
        return cur.fetchall()


def fetch_mail(mail_id: int, user_id: int):
    """Returns a raw mail"""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT data FROM mails WHERE id=? AND user_id=?", (mail_id, user_id))
        row = cur.fetchone()
        return row[0] if row else None


def delete_mail(mail_id: int, user_id: int):
    """Deletes a mail"""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM mails WHERE id=? AND user_id=?", (mail_id, user_id))
        conn.commit()
    return


def _hash_password(password: str) -> str:
    """Return a bcrypt hash as a UTF‑8 string."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def get_user_names(domain: str) -> list[str]:
    """Returns a username list for the given domain"""
    items = []
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT username FROM users")
        for row in cur.fetchall():
            r = str(row)
            if r.endswith(f"@{domain}"):
                items.append(r)

    return items
