"""Store extracted figures and check results in a SQLite database."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .extractors.base import Extraction
from .fields import FIELD_NAMES
from .validate import Issue

SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    report_id   TEXT NOT NULL,
    extractor   TEXT NOT NULL,
    fund_name   TEXT,
    quarter_end TEXT,
    currency    TEXT,
    error       TEXT,
    PRIMARY KEY (report_id, extractor)
);
CREATE TABLE IF NOT EXISTS figures (
    report_id TEXT NOT NULL,
    extractor TEXT NOT NULL,
    field     TEXT NOT NULL,
    value     REAL,
    page      INTEGER,
    PRIMARY KEY (report_id, extractor, field)
);
CREATE TABLE IF NOT EXISTS issues (
    report_id TEXT NOT NULL,
    extractor TEXT NOT NULL,
    rule      TEXT NOT NULL,
    message   TEXT NOT NULL,
    severity  TEXT NOT NULL DEFAULT 'warning'
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    # Databases created by version 0.1.0 have no severity column yet.
    columns = [row[1] for row in con.execute("PRAGMA table_info(issues)")]
    if "severity" not in columns:
        con.execute("ALTER TABLE issues ADD COLUMN severity TEXT NOT NULL DEFAULT 'warning'")
    return con


def save(con: sqlite3.Connection, extractor: str, extractions: list[Extraction], issues: list[Issue]) -> None:
    with con:
        for table in ("reports", "figures", "issues"):
            con.execute(f"DELETE FROM {table} WHERE extractor = ?", (extractor,))
        for ex in extractions:
            con.execute(
                "INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?)",
                (ex.report_id, extractor, ex.fund_name, ex.quarter_end, ex.currency, ex.error),
            )
            for f in FIELD_NAMES:
                con.execute(
                    "INSERT INTO figures VALUES (?, ?, ?, ?, ?)",
                    (ex.report_id, extractor, f, ex.values.get(f), ex.pages.get(f)),
                )
        con.executemany(
            "INSERT INTO issues VALUES (?, ?, ?, ?, ?)",
            [(i.report_id, extractor, i.rule, i.message, i.severity) for i in issues],
        )


def portfolio(con: sqlite3.Connection, extractor: str) -> list[dict]:
    """Latest quarter per fund, one row each."""
    rows = con.execute(
        """
        SELECT r.fund_name, r.quarter_end, r.currency,
               MAX(CASE WHEN f.field = 'commitment' THEN f.value END),
               MAX(CASE WHEN f.field = 'paid_in' THEN f.value END),
               MAX(CASE WHEN f.field = 'nav' THEN f.value END),
               MAX(CASE WHEN f.field = 'tvpi' THEN f.value END),
               MAX(CASE WHEN f.field = 'net_irr' THEN f.value END),
               (SELECT COUNT(*) FROM issues i WHERE i.report_id = r.report_id AND i.extractor = r.extractor
                AND i.severity = 'warning')
        FROM reports r JOIN figures f ON f.report_id = r.report_id AND f.extractor = r.extractor
        WHERE r.extractor = ?
        GROUP BY r.report_id
        HAVING r.quarter_end = (SELECT MAX(r2.quarter_end) FROM reports r2
                                WHERE r2.fund_name = r.fund_name AND r2.extractor = r.extractor)
        ORDER BY r.fund_name
        """,
        (extractor,),
    ).fetchall()
    keys = ["fund", "quarter_end", "currency", "commitment", "paid_in", "nav", "tvpi", "net_irr", "issues"]
    return [dict(zip(keys, row)) for row in rows]
