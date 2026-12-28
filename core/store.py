"""Persistent storage adapter.

When DATABASE_URL is configured (env var, or `database_url` in local
.streamlit/secrets.toml for development), users, watchlists, alerts and
portfolio rows are stored in Postgres via SQLAlchemy. When it is unset the
backend falls back to the existing local files under data/users/ unchanged.
"""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import Column, Float, Integer, MetaData, String, Table, delete, insert, select
from sqlalchemy.types import JSON

ROOT = Path(__file__).resolve().parents[1]
_engine_instance = None

meta = MetaData()
USERS = Table(
    "users", meta,
    Column("username", String, primary_key=True),
    Column("salt", String, nullable=False),
    Column("hash", String, nullable=False),
    Column("token", String, nullable=True),
)
BLOBS = Table(
    "user_blobs", meta,
    Column("username", String, primary_key=True),
    Column("kind", String, primary_key=True),  # watchlist | alerts
    Column("payload", JSON, nullable=False),
)
POSITIONS = Table(
    "portfolio_rows", meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String, nullable=False, index=True),
    Column("ticker", String),
    Column("market", String),
    Column("shares", Float),
    Column("avg_cost", Float),
    Column("date", String),
)


def database_url() -> str | None:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    try:
        import tomllib

        path = ROOT / ".streamlit" / "secrets.toml"
        if path.exists():
            cfg = tomllib.loads(path.read_text(encoding="utf-8"))
            value = cfg.get("DATABASE_URL") or cfg.get("database_url")
            if value:
                return str(value)
    except Exception:
        pass
    return None


def enabled() -> bool:
    return bool(database_url())


def _engine():
    global _engine_instance
    if _engine_instance is None:
        from sqlalchemy import create_engine

        url = database_url()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        _engine_instance = create_engine(
            url, pool_pre_ping=True, pool_size=3, max_overflow=2,
        )
        meta.create_all(_engine_instance)
    return _engine_instance


# ---------------------------------------------------------------- users
def load_users() -> dict:
    with _engine().connect() as conn:
        rows = conn.execute(select(USERS)).mappings()
        out = {}
        for row in rows:
            record = {"salt": row["salt"], "hash": row["hash"]}
            if row.get("token"):
                record["token"] = row["token"]
            out[row["username"]] = record
        return out


def save_users(users: dict) -> None:
    with _engine().begin() as conn:
        conn.execute(delete(USERS))
        for name, record in users.items():
            conn.execute(insert(USERS).values(
                username=name, salt=record["salt"], hash=record["hash"],
                token=record.get("token"),
            ))


# ---------------------------------------------------------------- json blobs (watchlist, alerts)
def get_json(username: str, kind: str, default):
    with _engine().connect() as conn:
        value = conn.scalar(
            select(BLOBS.c.payload).where(BLOBS.c.username == username, BLOBS.c.kind == kind)
        )
        return default if value is None else value


def set_json(username: str, kind: str, payload) -> None:
    with _engine().begin() as conn:
        conn.execute(delete(BLOBS).where(BLOBS.c.username == username, BLOBS.c.kind == kind))
        conn.execute(insert(BLOBS).values(username=username, kind=kind, payload=payload))


# ---------------------------------------------------------------- portfolio rows
def load_positions(username: str) -> list[dict]:
    with _engine().connect() as conn:
        rows = conn.execute(
            select(POSITIONS).where(POSITIONS.c.username == username).order_by(POSITIONS.c.id)
        ).mappings()
        return [{
            "Ticker": r["ticker"], "Market": r["market"], "Shares": r["shares"],
            "Avg Cost": r["avg_cost"], "Date": r["date"] or "",
        } for r in rows]


def replace_positions(username: str, rows: list[dict]) -> None:
    with _engine().begin() as conn:
        conn.execute(delete(POSITIONS).where(POSITIONS.c.username == username))
        for r in rows:
            conn.execute(insert(POSITIONS).values(
                username=username,
                ticker=str(r.get("Ticker", "")),
                market=str(r.get("Market", "US")),
                shares=float(r.get("Shares") or 0),
                avg_cost=float(r.get("Avg Cost") or 0),
                date=str(r.get("Date", "") or ""),
            ))
