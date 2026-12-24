"""Local account system: salted PBKDF2 password hashing and per-user data folders.

Pure Python (no UI). Accounts live in data/users.json and each account owns
data/users/<name>/ for its portfolio, alerts and watchlist.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USERS_PATH = ROOT / "data" / "users.json"
ITERATIONS = 200_000


def _load() -> dict:
    if not USERS_PATH.exists():
        return {}
    try:
        return json.loads(USERS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(users: dict) -> None:
    USERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    USERS_PATH.write_text(json.dumps(users, indent=2), encoding="utf-8")


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def valid_username(name: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9_\-]{3,24}", name or ""))


def user_dir(name: str) -> Path:
    path = ROOT / "data" / "users" / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def change_password(username: str, old: str, new: str) -> tuple[bool, str]:
    """Verify the current password, then store a fresh salted hash."""
    users = _load()
    record = users.get(username)
    if not record or _hash(old, record["salt"]) != record["hash"]:
        return False, "Current password is wrong."
    if len(new) < 6:
        return False, "New password must be at least 6 characters."
    salt = os.urandom(16).hex()
    users[username] = {"salt": salt, "hash": _hash(new, salt)}
    _save(users)
    return True, "Password changed. Remembered devices were signed out."
