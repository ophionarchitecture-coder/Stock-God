"""Local account system: sign up / log in so users never share data.

Passwords are stored only as salted PBKDF2-SHA256 hashes in data/users.json,
and each account gets its own folder under data/users/<name>/.
For public internet deployment, prefer st.login (OIDC) over this local gate.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

import streamlit as st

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


def current_user() -> str | None:
    return st.session_state.get("user")


def user_dir() -> Path:
    """Private data folder for the signed-in account."""
    name = current_user() or "guest"
    path = ROOT / "data" / "users" / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def logout() -> None:
    st.session_state.pop("user", None)
    st.rerun()


def require_login() -> str:
    """Render the account gate and stop the page until someone is signed in."""
    if current_user():
        return current_user()

    st.markdown(
        '<div class="sg-title" style="text-align:center;margin-top:3rem">👑 Stock God</div>'
        '<div class="sg-sub" style="text-align:center">Sign in or create an account — '
        'your portfolio, alerts and watchlist stay private to you.</div>',
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        login_tab, signup_tab = st.tabs(["Log in", "Create account"])
        with login_tab:
            with st.form("login_form"):
                username = st.text_input("Username", key="login_user")
                password = st.text_input("Password", type="password", key="login_pass")
                submitted = st.form_submit_button("Log in", width="stretch")
            if submitted:
                name = username.strip().lower()
                record = _load().get(name)
                if record and _hash(password, record["salt"]) == record["hash"]:
                    st.session_state["user"] = name
                    st.rerun()
                else:
                    st.error("Wrong username or password.")
        with signup_tab:
            with st.form("signup_form"):
                new_user = st.text_input("Choose a username", key="signup_user",
                                         help="3–24 characters: letters, numbers, _ or -")
                new_pass = st.text_input("Create a password", type="password", key="signup_pass",
                                         help="At least 6 characters.")
                confirm = st.text_input("Repeat password", type="password", key="signup_confirm")
                created = st.form_submit_button("Create account", width="stretch")
            if created:
                name = new_user.strip().lower()
                users = _load()
                if not valid_username(name):
                    st.error("Username must be 3–24 characters (letters, numbers, _ or -).")
                elif name in users:
                    st.error("That username is already taken.")
                elif len(new_pass) < 6:
                    st.error("Password must be at least 6 characters.")
                elif new_pass != confirm:
                    st.error("The passwords do not match.")
                else:
                    salt = os.urandom(16).hex()
                    users[name] = {"salt": salt, "hash": _hash(new_pass, salt)}
                    _save(users)
                    st.session_state["user"] = name
                    st.rerun()
    st.stop()


def sidebar_account() -> None:
    st.sidebar.markdown("---")
    st.sidebar.caption(f"Signed in as **{current_user() or 'guest'}**")
    st.sidebar.button("Log out", on_click=logout, width="stretch")
