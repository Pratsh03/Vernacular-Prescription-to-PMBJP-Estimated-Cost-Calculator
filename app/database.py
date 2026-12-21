"""SQLite storage layer (standard library only - zero external setup).

The database stores ONLY the public PMBJP catalogue and a brand-name synonym
map.  No prescription images, patient details, doctor names or phone numbers
are ever written to disk.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "pmbjp.db"

DB_PATH = Path(os.environ.get("PMBJP_DB_PATH", DEFAULT_DB_PATH))

SCHEMA = """
CREATE TABLE IF NOT EXISTS pmbjp_catalog (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    drug_code       TEXT    NOT NULL,
    generic_name    TEXT    NOT NULL,
    strength        TEXT    NOT NULL DEFAULT '',
    unit_type       TEXT    NOT NULL DEFAULT 'Strip',
    pack_size       INTEGER NOT NULL CHECK (pack_size > 0),
    mrp             REAL    NOT NULL CHECK (mrp > 0),
    catalog_version TEXT    NOT NULL,
    UNIQUE (drug_code, catalog_version)
);

CREATE TABLE IF NOT EXISTS brand_synonyms (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_name              TEXT    NOT NULL UNIQUE,
    drug_code               TEXT    NOT NULL,
    note                    TEXT    NOT NULL DEFAULT '',
    approx_private_unit_mrp REAL
);

-- Anonymised field-study metrics ONLY. There is deliberately no column for a
-- patient name, doctor name, phone number, prescription image or file name.
CREATE TABLE IF NOT EXISTS evaluation_logs (
    id                         INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp                  TEXT    NOT NULL,
    total_items_entered        INTEGER NOT NULL,
    matched_items_count        INTEGER NOT NULL,
    unmatched_items_count      INTEGER NOT NULL,
    match_rate_pct             REAL    NOT NULL,
    estimated_pmbjp_total      REAL    NOT NULL,
    optional_private_mrp_total REAL,
    estimated_savings_amt      REAL,
    savings_pct                REAL,
    language_used              TEXT    NOT NULL DEFAULT 'en'
);

CREATE INDEX IF NOT EXISTS idx_catalog_drug_code ON pmbjp_catalog (drug_code);
CREATE INDEX IF NOT EXISTS idx_synonym_drug_code ON brand_synonyms (drug_code);
CREATE INDEX IF NOT EXISTS idx_eval_timestamp ON evaluation_logs (timestamp);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL DEFAULT '',
    email         TEXT    UNIQUE,
    phone         TEXT    UNIQUE,
    password_hash TEXT    NOT NULL DEFAULT '',
    google_sub    TEXT    UNIQUE,
    avatar_url    TEXT    NOT NULL DEFAULT '',
    created_at    TEXT    NOT NULL,
    last_login_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token      TEXT    PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT    NOT NULL,
    expires_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_prescriptions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title         TEXT    NOT NULL DEFAULT 'Prescription Estimate',
    items_json    TEXT    NOT NULL,
    pmbjp_total   REAL    NOT NULL DEFAULT 0,
    private_total REAL,
    created_at    TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_saved_rx_user ON saved_prescriptions (user_id);
"""


def get_conn() -> sqlite3.Connection:
    """Open a connection to the local SQLite file (created on demand)."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables and seed the catalogue on first start."""
    from app.seed_data import seed_if_empty

    with get_conn() as conn:
        conn.executescript(SCHEMA)
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(brand_synonyms)")}
        if "approx_private_unit_mrp" not in cols:
            conn.execute("ALTER TABLE brand_synonyms ADD COLUMN approx_private_unit_mrp REAL")
            conn.commit()
    seed_if_empty()


def fetch_catalog(catalog_version: str | None = None) -> list[dict]:
    """Return every catalogue row as a plain dict."""
    query = "SELECT * FROM pmbjp_catalog WHERE mrp > 0"
    params: tuple = ()
    if catalog_version:
        query += " AND catalog_version = ?"
        params = (catalog_version,)
    query += " ORDER BY generic_name COLLATE NOCASE"
    with get_conn() as conn:
        return [dict(row) for row in conn.execute(query, params)]


def fetch_synonyms() -> list[dict]:
    with get_conn() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM brand_synonyms")]


def active_catalog_version() -> str:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT catalog_version FROM pmbjp_catalog "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return row["catalog_version"] if row else ""
