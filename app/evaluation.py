"""Anonymised field-study logging and aggregate analytics.

Privacy contract
----------------
``evaluation_logs`` stores aggregate counts and rupee amounts only.  There is no
column for a patient name, age, phone number, doctor name, prescription image,
file name or raw medicine text.  Nothing here can identify a household.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from app.database import get_conn

LANGUAGES = ("en", "hi", "kn")

BASE_COLUMNS = (
    "id",
    "timestamp",
    "total_items_entered",
    "matched_items_count",
    "unmatched_items_count",
    "match_rate_pct",
    "estimated_pmbjp_total",
    "optional_private_mrp_total",
    "estimated_savings_amt",
    "savings_pct",
    "language_used",
)

EXPORT_HEADERS = (
    "id",
    "timestamp_utc",
    "total_items_entered",
    "matched_items_count",
    "unmatched_items_count",
    "match_rate_pct",
    "estimated_pmbjp_total_inr",
    "optional_private_mrp_total_inr",
    "estimated_savings_amt_inr",
    "savings_pct",
    "language_used",
)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def match_rate_pct(total_items: int, matched_items: int) -> float:
    if total_items <= 0:
        return 0.0
    return round((matched_items / total_items) * 100, 2)


def savings_metrics(pmbjp_total: float, private_total: float | None) -> dict:
    """Savings are reported only when a private pharmacy bill was supplied."""
    if private_total is None or private_total <= 0:
        return {
            "private_mrp_total": None,
            "estimated_savings_amt": None,
            "savings_pct": None,
        }
    savings = round(float(private_total) - float(pmbjp_total), 2)
    pct = round((savings / float(private_total)) * 100, 2)
    return {
        "private_mrp_total": round(float(private_total), 2),
        "estimated_savings_amt": savings,
        "savings_pct": pct,
    }


def log_evaluation(
    *,
    total_items: int,
    matched_items: int,
    total: float,
    private_total: float | None = None,
    lang: str = "en",
) -> int:
    """Insert one anonymised row and return its id."""
    total_items = max(int(total_items), 0)
    matched_items = max(min(int(matched_items), total_items), 0)
    unmatched_items = max(total_items - matched_items, 0)
    metrics = savings_metrics(total, private_total)
    language = lang if lang in LANGUAGES else "en"

    with get_conn() as conn:
        cursor = conn.execute(
            "INSERT INTO evaluation_logs ("
            "timestamp, total_items_entered, matched_items_count, unmatched_items_count, "
            "match_rate_pct, estimated_pmbjp_total, optional_private_mrp_total, "
            "estimated_savings_amt, savings_pct, language_used"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                _now(),
                total_items,
                matched_items,
                unmatched_items,
                match_rate_pct(total_items, matched_items),
                round(float(total), 2),
                metrics["private_mrp_total"],
                metrics["estimated_savings_amt"],
                metrics["savings_pct"],
                language,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def update_evaluation(
    evaluation_id: int,
    *,
    private_total: float | None = None,
    lang: str | None = None,
) -> dict | None:
    """Attach a household's private bill (or correct the language) to a row."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM evaluation_logs WHERE id = ?", (evaluation_id,)
        ).fetchone()
        if row is None:
            return None

        updates: dict[str, object] = {}
        if private_total is not None:
            metrics = savings_metrics(row["estimated_pmbjp_total"], private_total)
            updates["optional_private_mrp_total"] = metrics["private_mrp_total"]
            updates["estimated_savings_amt"] = metrics["estimated_savings_amt"]
            updates["savings_pct"] = metrics["savings_pct"]
        if lang is not None:
            updates["language_used"] = lang if lang in LANGUAGES else "en"

        if updates:
            assignments = ", ".join(f"{column} = ?" for column in updates)
            conn.execute(
                f"UPDATE evaluation_logs SET {assignments} WHERE id = ?",
                (*updates.values(), evaluation_id),
            )
            conn.commit()
        updated = conn.execute(
            "SELECT * FROM evaluation_logs WHERE id = ?", (evaluation_id,)
        ).fetchone()

    result = dict(updated)
    result["savings"] = savings_metrics(
        result["estimated_pmbjp_total"], result.get("optional_private_mrp_total")
    )
    return result


def fetch_evaluations(limit: int = 500) -> list[dict]:
    limit = max(1, min(int(limit), 20000))
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM evaluation_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


def summary(limit: int = 5000) -> dict:
    """Everything the dashboard needs, computed from anonymised rows only."""
    rows = fetch_evaluations(limit=limit)
    prescriptions = len(rows)
    matched_total = sum(int(r["matched_items_count"]) for r in rows)
    unmatched_total = sum(int(r["unmatched_items_count"]) for r in rows)
    match_values = [float(r["match_rate_pct"]) for r in rows]
    billed = [r for r in rows if r.get("optional_private_mrp_total") is not None]
    savings_values = [
        float(r["estimated_savings_amt"])
        for r in billed
        if r.get("estimated_savings_amt") is not None
    ]
    savings_pct_values = [
        float(r["savings_pct"])
        for r in billed
        if r.get("savings_pct") is not None
    ]
    language_counts = {code: 0 for code in LANGUAGES}
    for row in rows:
        code = row.get("language_used") or "en"
        if code in language_counts:
            language_counts[code] += 1
        else:
            language_counts["en"] += 1

    comparison = [
        {
            "label": f"#{row['id']}",
            "pmbjp": round(float(row["estimated_pmbjp_total"]), 2),
            "private": round(float(row["optional_private_mrp_total"]), 2),
        }
        for row in reversed(billed[:12])
    ]

    return {
        "generated_at": _now(),
        "totals": {
            "prescriptions": prescriptions,
            "avg_match_rate": _mean(match_values),
            "total_savings": round(sum(savings_values), 2),
            "avg_savings_pct": _mean(savings_pct_values),
            "matched_items": matched_total,
            "unmatched_items": unmatched_total,
            "bills_compared": len(billed),
        },
        "match_breakdown": {"matched": matched_total, "unmatched": unmatched_total},
        "comparison": comparison,
        "languages": language_counts,
        "recent": rows[:25],
        "catalog_version": "",
    }


def export_csv() -> str:
    """Anonymised metrics table for the VTU report/viva slides."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(EXPORT_HEADERS)
    for row in reversed(fetch_evaluations(limit=20000)):
        writer.writerow(
            [
                row["id"],
                row["timestamp"],
                row["total_items_entered"],
                row["matched_items_count"],
                row["unmatched_items_count"],
                row["match_rate_pct"],
                row["estimated_pmbjp_total"],
                "" if row["optional_private_mrp_total"] is None else row["optional_private_mrp_total"],
                "" if row["estimated_savings_amt"] is None else row["estimated_savings_amt"],
                "" if row["savings_pct"] is None else row["savings_pct"],
                row["language_used"],
            ]
        )
    return buffer.getvalue()
