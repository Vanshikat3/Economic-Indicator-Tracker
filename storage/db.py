"""
storage/db.py
=============
Thin SQLite layer. One long/tidy table holds every observation for every
series, so the schema never changes when you add indicators.

    observations(series_key, date, value, fetched_at)

Idempotent upsert (PRIMARY KEY on series_key+date) means you can re-run the
fetcher as often as you like without creating duplicates.
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "macro.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    series_key TEXT NOT NULL,
    date       TEXT NOT NULL,          -- ISO 8601, period end
    value      REAL,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (series_key, date)
);
CREATE INDEX IF NOT EXISTS idx_obs_key ON observations(series_key);
"""


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(_SCHEMA)
    return conn


def upsert(series_key: str, frame: pd.DataFrame) -> int:
    """
    `frame` must have a DatetimeIndex (or 'date' column) and a 'value' column.
    Returns the number of rows written. Last-write-wins on conflict.
    """
    if frame is None or frame.empty:
        return 0

    df = frame.copy()
    if "date" not in df.columns:
        df = df.reset_index().rename(columns={df.index.name or "index": "date"})
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df[["date", "value"]].dropna(subset=["value"])

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = [(series_key, r.date, float(r.value), now) for r in df.itertuples()]

    with _connect() as conn:
        conn.executemany(
            "INSERT INTO observations (series_key, date, value, fetched_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(series_key, date) DO UPDATE SET "
            "value=excluded.value, fetched_at=excluded.fetched_at",
            rows,
        )
    return len(rows)


def read(series_key: str) -> pd.DataFrame:
    """Return a single series as a DataFrame indexed by date."""
    with _connect() as conn:
        df = pd.read_sql_query(
            "SELECT date, value FROM observations "
            "WHERE series_key = ? ORDER BY date",
            conn, params=(series_key,), parse_dates=["date"],
        )
    return df.set_index("date")


def last_updated(series_key: str) -> str | None:
    with _connect() as conn:
        cur = conn.execute(
            "SELECT MAX(fetched_at) FROM observations WHERE series_key = ?",
            (series_key,),
        )
        return cur.fetchone()[0]


def coverage() -> pd.DataFrame:
    """Diagnostic: rows + latest date per series. Handy for the app footer."""
    with _connect() as conn:
        return pd.read_sql_query(
            "SELECT series_key, COUNT(*) AS n, MAX(date) AS latest, "
            "MAX(fetched_at) AS fetched_at FROM observations GROUP BY series_key",
            conn,
        )
