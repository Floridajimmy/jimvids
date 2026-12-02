"""Lightweight authentication for JimVids private instances.
PBKDF2-HMAC-SHA256 password hashing (stdlib only), HMAC-signed sessions
stored in SQLite, and first-run credential provisioning.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Optional
from fastapi import Cookie, Header, HTTPException, Request, status
from pydantic import BaseModel
from backend import database as db
from backend.config import BASE_DIR, load_config

logger = logging.getLogger("jimvids.auth")

PBKDF2_ITERS = 150_000
SESSION_DAYS = 14
CREDENTIALS_FILE = BASE_DIR / "auth_credentials.json"
SECRET_FILE = BASE_DIR / ".session_secret"


def _session_secret() -> bytes:
    if not SECRET_FILE.exists():
        SECRET_FILE.write_bytes(secrets.token_bytes(32))
    return SECRET_FILE.read_bytes()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERS)
    return base64.b64encode(salt).decode("ascii") + "$" + base64.b64encode(dk).decode("ascii")


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_b64, dk_b64 = stored.split("$", 1)
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(dk_b64.encode("ascii"))
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERS)
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


def _now() -> str:
    return datetime.now(UTC).isoformat()


class User(BaseModel):
    id: int
    username: str
    role: str = "admin"
    created_at: str
    last_login_at: Optional[str] = None


class SessionToken(BaseModel):
    token: str
    user: User
    expires_at: str


def init_auth_tables() -> None:
    with db._conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT DEFAULT 'admin',
                created_at TEXT,
                last_login_at TEXT
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_exp ON sessions(expires_at);
            """
        )


def _row_to_user(row: sqlite3.Row | dict) -> User:
    return User(
        id=row["id"],
        username=row["username"],
        role=row["role"] or "admin",
        created_at=row["created_at"],
        last_login_at=row["last_login_at"],
    )


def get_user_by_id(user_id: int) -> Optional[User]:
    with db._conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_user(row) if row else None


def get_user_by_name(username: str) -> Optional[tuple[User, str]]:
    with db._conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
        if not row:
            return None
        return _row_to_user(row), row["password_hash"]


def count_users() -> int:
    with db._conn() as conn:
        return conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]


def create_user(username: str, password: str, role: str = "admin") -> tuple[User, str]:
    pw = hash_password(password)
    with db._conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            (username.strip(), pw, role, _now()),
        )
        user_id = cur.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row), password


def ensure_default_user() -> tuple[User, str, bool]:
    """Ensures at least one user exists. Returns (user, raw_password, was_created)."""
    init_auth_tables()
    if count_users() == 0:
        raw = "jv-" + secrets.token_urlsafe(9)
        user, _ = create_user("admin", raw)
        CREDENTIALS_FILE.write_text(
            json.dumps(
                {
                    "username": user.username,
                    "password": raw,
                    "created_at": _now(),
                    "note": "JimVids private login — keep this file safe or delete it after memorizing",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        logger.warning(
            "First run: created default login username '%s'. Password saved to %s",
            user.username,
            CREDENTIALS_FILE,
        )
        return user, raw, True
    user, _ = get_user_by_name("admin") or (None, "")
    saved = ""
    if CREDENTIALS_FILE.exists():
        try:
            saved = json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8")).get("password", "")
        except Exception:
            saved = ""
    return user, saved, False


def authenticate(username: str, password: str) -> Optional[User]:
    res = get_user_by_name(username)
    if not res:
        return None
    user, pw_hash = res
    if not verify_password(password, pw_hash):
        return None
    with db._conn() as conn:
        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (_now(), user.id))
    user.last_login_at = _now()
    return user


def create_session(user: User) -> SessionToken:
    token = secrets.token_urlsafe(32)
    exp = (datetime.now(UTC) + timedelta(days=SESSION_DAYS)).isoformat()
    with db._conn() as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token, user.id, exp, _now()),
        )
    return SessionToken(token=token, user=user, expires_at=exp)


def get_session(token: str) -> Optional[User]:
    if not token:
        return None
    with db._conn() as conn:
        row = conn.execute(
            """SELECT u.* FROM sessions s
               JOIN users u ON u.id = s.user_id
               WHERE s.token = ? AND s.expires_at > ?""",
            (token, _now()),
        ).fetchone()
        return _row_to_user(row) if row else None


def revoke_session(token: str) -> None:
    with db._conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def revoke_all_sessions(user_id: int) -> None:
    with db._conn() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


def change_password(user: User, new_password: str) -> None:
    with db._conn() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new_password), user.id),
        )
    revoke_all_sessions(user.id)
    if CREDENTIALS_FILE.exists():
        try:
            CREDENTIALS_FILE.unlink()
        except OSError:
            pass


def get_current_user(request: Request) -> Optional[User]:
    token = None
    auth_h = request.headers.get("authorization")
    if auth_h and auth_h.lower().startswith("bearer "):
        token = auth_h.split(" ", 1)[1].strip()
    if not token:
        token = request.cookies.get("jv_session")
    if not token:
        return None
    return get_session(token)


def require_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    jv_session: Optional[str] = Cookie(default=None),
) -> User:
    user = get_current_user(request, authorization, jv_session)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return user
