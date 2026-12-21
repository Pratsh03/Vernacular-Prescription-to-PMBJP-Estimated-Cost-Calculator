#!/usr/bin/env python3
"""Import a real official PMBJP product/price list (CSV **or** Excel) and brand synonyms.

Typical use
-----------
    # 1. Download the current PMBJP product list from https://janaushadhi.gov.in
    # 2. Put it in data/ (CSV or XLSX), then:
    python import_catalog.py --csv data/pmbjp_product_list.xlsx --version PMBJP-2026-v2 --dry-run
    python import_catalog.py --csv data/pmbjp_product_list.xlsx --version PMBJP-2026-v2 --replace

    # 3. Add your own brand -> generic map (200+ rows is fine):
    python import_catalog.py --synonyms data/brand_synonyms.csv

Messy headers are handled automatically ("Drug Code", "Generic Name",
"Unit Size", "MRP", "Group Name", ...).  Unit strings such as "10's",
"15 Tabs", "14 Caps", "60 ml", "1 Vial" are converted to a numeric pack size
and a clean unit type.

Columns in the catalogue file may be named (case/spacing/punctuation ignored):
    drug_code, generic_name, strength, unit_type, pack_size / unit_size, mrp

Synonym CSV columns:
    brand_name, generic_salt, strength, drug_code
``generic_salt`` + ``strength`` may replace ``drug_code``; the code is then
resolved against the imported/current catalogue (a warning is printed).
"""

from __future__ import annotations

import argparse
import csv
import re
import sys

from app.catalog_import import load_catalog_file
from app.database import SCHEMA, active_catalog_version, fetch_catalog, get_conn
from app.matching import match_tokens, suggest

SYNONYM_REQUIRED = ["brand_name"]


def create_schema(seed_demo: bool) -> None:
    """Create tables without silently mixing in demo rows (unless requested)."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
    if seed_demo:
        from app.seed_data import seed_if_empty

        seed_if_empty()


def _clean(value: object) -> str:
    return str(value or "").strip()


def _normalise_row(raw: dict, headers: list[str]) -> dict[str, str]:
    row: dict[str, str] = {}
    for key, value in raw.items():
        if key is None:
            continue
        row[key.strip().lower()] = _clean(value)
    for header in headers:
        row.setdefault(header, "")
    return row


def resolve_drug_code(salt: str, strength: str, catalog: list[dict]) -> tuple[str | None, str]:
    """Find a catalogue code for a generic salt + strength without a code column."""
    salt_tokens = match_tokens(salt)
    if not salt_tokens:
        return None, "generic salt is empty"
    exact = [row for row in catalog if salt_tokens.issubset(match_tokens(row["generic_name"]))]
    if strength:
        numbers = set(re.findall(r"\d+(?:\.\d+)?", strength))
        narrowed = [
            row for row in exact
            if numbers.issubset(set(re.findall(r"\d+(?:\.\d+)?", row["generic_name"])))
        ]
        if len(narrowed) == 1:
            return narrowed[0]["drug_code"], ""
        if len(narrowed) > 1:
            return None, f"several catalogue rows contain {salt} ({strength})"
    if len(exact) == 1:
        return exact[0]["drug_code"], ""
    if len(exact) > 1:
        return None, f"several catalogue rows contain {salt}; add a strength or drug_code"
    guesses = suggest(salt, strength, catalog, [])
    if guesses and guesses[0]["confidence"] >= 85:
        return guesses[0]["drug_code"], f"fuzzy match {guesses[0]['confidence']}% to {guesses[0]['drug_code']}"
    return None, "no catalogue match for this generic salt"


def load_synonyms(path: str, catalog: list[dict]) -> tuple[list[tuple], list[str], list[str]]:
    rows: list[tuple] = []
    errors: list[str] = []
    warnings: list[str] = []
    known_codes = {row["drug_code"] for row in catalog}

    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        headers = [name.strip().lower() for name in (reader.fieldnames or []) if name]
        if "brand_name" not in headers:
            return [], ["Missing required column: brand_name"], []
        if "drug_code" not in headers and "generic_salt" not in headers:
            return [], ["Provide either a drug_code column or a generic_salt column."], []

        for line_no, raw in enumerate(reader, start=2):
            row = _normalise_row(raw, headers)
            brand = row.get("brand_name", "")
            code = row.get("drug_code", "")
            salt = row.get("generic_salt", "") or row.get("generic_name", "")
            strength = row.get("strength", "")
            note = row.get("note", "")
            raw_priv = row.get("approx_private_unit_mrp", "")
            priv_mrp: float | None = None
            if raw_priv:
                try:
                    val = float(raw_priv)
                    if val < 0:
                        raise ValueError("negative")
                    priv_mrp = round(val, 2)
                except ValueError:
                    errors.append(f"line {line_no}: {brand} -> invalid approx_private_unit_mrp {raw_priv!r}")
                    continue

            if not brand:
                errors.append(f"line {line_no}: brand_name is empty")
                continue

            if not code:
                if not salt:
                    errors.append(f"line {line_no}: need drug_code or generic_salt")
                    continue
                code, hint = resolve_drug_code(salt, strength, catalog)
                if not code:
                    errors.append(f"line {line_no}: {brand} -> {hint}")
                    continue
                if hint:
                    warnings.append(f"line {line_no}: {brand} {hint}")

            if known_codes and code not in known_codes:
                warnings.append(
                    f"line {line_no}: {brand} -> code {code} is not in the current catalogue; "
                    "it will never show a price"
                )
            rows.append((brand, code, note or salt or "", priv_mrp))

    return rows, errors, warnings


def main(argv: list[str] | None = None) -> int:
    # Windows consoles default to cp1252 and crash on the ₹ symbol.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--csv", "--file", dest="csv", help="Catalogue file: .csv, .xlsx or .xlsm")
    parser.add_argument("--synonyms", help="Brand-name synonym CSV (brand_name, generic_salt, strength, drug_code)")
    parser.add_argument("--version", default="PMBJP-2026-v1", help="catalog_version label for the rows")
    parser.add_argument("--replace", action="store_true", help="Delete existing rows for this version first")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report without writing")
    parser.add_argument("--seed-demo", action="store_true", help="Also load the built-in demo catalogue if the DB is empty")
    parser.add_argument("--preview", type=int, default=5, help="How many parsed rows to print (default 5)")
    args = parser.parse_args(argv)

    if not args.csv and not args.synonyms:
        parser.error("provide --csv and/or --synonyms")

    create_schema(seed_demo=args.seed_demo)

    if args.csv:
        result = load_catalog_file(args.csv, args.version)
        mapping = result.get("header_map", {})
        if mapping:
            print("Detected columns:")
            for field, index in sorted(mapping.items(), key=lambda pair: pair[1]):
                header = result.get("columns_in_file", [])[index] if index < len(result.get("columns_in_file", [])) else ""
                print(f"  {header!r} -> {field}")
        else:
            print("No recognisable header row found in the first 15 rows.", file=sys.stderr)

        for message in result.get("warnings", [])[:20]:
            print(f"  ~ {message}", file=sys.stderr)
        for message in result.get("errors", [])[:20]:
            print(f"  ! {message}", file=sys.stderr)

        rows = result.get("rows", [])
        print(
            f"Catalogue: {len(rows)} valid row(s) for version {args.version}"
            f" ({len(result.get('errors', []))} rejected, {len(result.get('warnings', []))} warning(s))."
        )

        if result.get("preview") and args.preview > 0:
            print("Parsed sample:")
            for item in result["preview"][: args.preview]:
                print(
                    f"  {item['drug_code']} | {item['generic_name'][:52]:52} | "
                    f"{item['strength'][:14]:14} | {item['unit_type']:8} x {item['pack_size']:<4} | "
                    f"₹{item['mrp']:.2f}"
                    + (f"  [{item['note']}]" if item["note"] else "")
                )

        if not rows:
            print(
                f"Nothing could be imported: all {len(result.get('errors', []))} row(s) "
                "were rejected. Check the column mapping printed above.",
                file=sys.stderr,
            )
            return 1
        if result.get("errors"):
            print(
                f"Warning: {len(result['errors'])} row(s) were skipped (shown above). "
                "The valid rows are still imported; fix and re-run to include them.",
                file=sys.stderr,
            )

        if args.dry_run:
            print("Dry run — nothing written.")
        else:
            with get_conn() as conn:
                if args.replace:
                    conn.execute(
                        "DELETE FROM pmbjp_catalog WHERE catalog_version = ?", (args.version,)
                    )
                conn.executemany(
                    "INSERT INTO pmbjp_catalog "
                    "(drug_code, generic_name, strength, unit_type, pack_size, mrp, catalog_version) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(drug_code, catalog_version) DO UPDATE SET "
                    "generic_name = excluded.generic_name, strength = excluded.strength, "
                    "unit_type = excluded.unit_type, pack_size = excluded.pack_size, mrp = excluded.mrp",
                    rows,
                )
                conn.commit()
            print(f"Imported {len(rows)} rows into the local SQLite database ({args.version}).")

    if args.synonyms:
        catalog = fetch_catalog(active_catalog_version() or None)
        rows, errors, warnings = load_synonyms(args.synonyms, catalog)
        for message in warnings[:20]:
            print(f"  ~ {message}", file=sys.stderr)
        for message in errors[:20]:
            print(f"  ! {message}", file=sys.stderr)
        if errors:
            print(
                f"Synonym import aborted: {len(errors)} invalid row(s) in {args.synonyms}",
                file=sys.stderr,
            )
            return 1
        print(f"Synonyms: {len(rows)} valid row(s).")
        if args.dry_run:
            print("Dry run — nothing written.")
        else:
            with get_conn() as conn:
                conn.executemany(
                    "INSERT INTO brand_synonyms (brand_name, drug_code, note, approx_private_unit_mrp) "
                    "VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(brand_name) DO UPDATE SET "
                    "drug_code = excluded.drug_code, note = excluded.note, "
                    "approx_private_unit_mrp = excluded.approx_private_unit_mrp",
                    rows,
                )
                conn.commit()
            print("Synonym map updated.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
