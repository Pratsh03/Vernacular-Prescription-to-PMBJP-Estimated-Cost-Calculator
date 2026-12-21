"""Robust parsing for real official PMBJP price lists (CSV or Excel).

Real files from janaushadhi.gov.in are messy: headers vary between releases
("Drug Code" / "Item Code", "Unit Size" / "Pack Size"), prices carry "₹" and
"/-", and the unit column mixes "10's", "15 Tabs", "60 ml" and "1 Vial".
This module normalises all of that into the six catalogue columns the app needs.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

CANONICAL_FIELDS = (
    "drug_code",
    "generic_name",
    "strength",
    "unit_type",
    "unit_size",
    "pack_size",
    "mrp",
    "group_name",
)

# normalised header text -> canonical field
HEADER_ALIASES: dict[str, str] = {
    # drug code
    "drugcode": "drug_code",
    "drugcd": "drug_code",
    "code": "drug_code",
    "itemcode": "drug_code",
    "productcode": "drug_code",
    "pmbjpcode": "drug_code",
    "skucode": "drug_code",
    "srno": "drug_code",
    "sno": "drug_code",
    # generic name
    "genericname": "generic_name",
    "genericsalt": "generic_name",
    "generic": "generic_name",
    "salt": "generic_name",
    "saltcomposition": "generic_name",
    "composition": "generic_name",
    "medicinename": "generic_name",
    "nameofmedicine": "generic_name",
    "drugname": "generic_name",
    "productname": "generic_name",
    "itemname": "generic_name",
    "name": "generic_name",
    # strength
    "strength": "strength",
    "strengthdosage": "strength",
    "dosage": "strength",
    "dose": "strength",
    # type / pack
    "unittype": "unit_type",
    "packtype": "unit_type",
    "type": "unit_type",
    "packsize": "pack_size",
    "packof": "pack_size",
    "unitsperpack": "pack_size",
    "unitsize": "unit_size",
    "packdescription": "unit_size",
    "size": "unit_size",
    "pack": "unit_size",
    "unit": "unit_size",
    # price
    "mrp": "mrp",
    "mrprupees": "mrp",
    "mrpins": "mrp",
    "mrpvalue": "mrp",
    "maximumretailprice": "mrp",
    "rate": "mrp",
    "price": "mrp",
    # grouping (kept for the report, not stored)
    "groupname": "group_name",
    "group": "group_name",
    "category": "group_name",
    "therapeuticgroup": "group_name",
    "segment": "group_name",
}

SINGLE_CONTAINER_UNITS = {"Bottle", "Vial", "Tube"}

STRENGTH_IN_NAME = re.compile(
    r"(\d+(?:\.\d+)?\s*(?:mg|mcg|ml|gm|iu|g|%)"
    r"(?:\s*/\s*\d+(?:\.\d+)?\s*(?:ml|mg|mcg|g))?)",
    re.IGNORECASE,
)

UNIT_WORD_ORDER = (
    ("Inhaler", ("inhaler", " mdi", " dpi", "doses", " md ")),
    ("Sachet", ("sachet", "powder", "granule")),
    ("Vial", ("vial", "ampoule", " amp ", "injection", "inj ")),
    ("Tube", ("tube", "cream", "ointment", "gel", " gm", "gram")),
    ("Bottle", ("bottle", " ml", " ltr", "litre", "liter", "syrup", "syp", "susp", "drop", "solution")),
    ("Strip", ("strip", "tab", "tablet", "cap", "capsule", "blister", "'s")),
)


def normalize_header(value: object) -> str:
    text = str(value or "").lower()
    text = text.replace("₹", "")
    return re.sub(r"[^a-z0-9]", "", text)


# Headers that are only a fallback when a more specific column exists, e.g.
# "Sr. No." must never win over "Item Code", and "Name" must not beat
# "Generic Name".
GENERIC_ALIASES = {"srno", "sno", "code", "name", "size", "pack", "unit", "type", "price", "rate"}


def build_header_map(fieldnames: list[object]) -> dict[str, int]:
    """Map canonical field name -> column index, tolerant of header wording."""
    mapping: dict[str, int] = {}
    chosen_is_generic: dict[str, bool] = {}
    for index, raw in enumerate(fieldnames):
        key = normalize_header(raw)
        canonical = HEADER_ALIASES.get(key)
        if not canonical:
            continue
        is_generic = key in GENERIC_ALIASES
        if canonical not in mapping:
            mapping[canonical] = index
            chosen_is_generic[canonical] = is_generic
        elif chosen_is_generic[canonical] and not is_generic:
            mapping[canonical] = index
            chosen_is_generic[canonical] = False
    return mapping


def _unit_from_text(text: str) -> str:
    padded = f" {text.lower()} "
    for unit, needles in UNIT_WORD_ORDER:
        if any(needle in padded for needle in needles):
            return unit
    return ""


def parse_unit_size(raw: object) -> tuple[int, str, str]:
    """Return ``(pack_size, unit_type, note)`` for strings like "10's" or "60 ml".

    Countable units (tablets, capsules, sachets, doses) keep their number.
    A single container - bottle, vial or tube - always counts as one pack, per
    the app's pricing model (quantity for those products is in containers).
    """
    text = str(raw or "").strip()
    if not text:
        return 1, "Strip", "unit size was empty; defaulted to 1 Strip"

    lower = text.lower()
    unit = _unit_from_text(lower)

    multi = re.match(r"^\s*(\d{1,4})\s*[xX*×]\s*(\d{1,4})\s*$", lower)
    if multi:
        first, second = int(multi.group(1)), int(multi.group(2))
        total = first * second
        if total > 0:
            return total, unit or "Strip", f"multi-pack {first} x {second} = {total} units"

    numbers = re.findall(r"\d+(?:\.\d+)?", lower)
    pack = 1
    if numbers:
        value = float(numbers[0])
        if value.is_integer() and value >= 1:
            pack = int(value)

    note = ""
    if unit in SINGLE_CONTAINER_UNITS:
        if pack > 1:
            note = f"single container ({text}); counted as 1 {unit}"
        pack = 1
    elif pack <= 0:
        pack = 1

    if not unit:
        unit = "Strip"
        note = f"unit type not recognised in {text!r}; defaulted to Strip"
    return pack, unit, note


def parse_money(raw: object) -> float:
    """Read "₹5.50", "Rs. 5.50/-" or "5,50" style cells."""
    text = str(raw or "").strip()
    text = text.replace(",", "").replace("₹", "")
    text = re.sub(r"(?i)\brs\.?\b", "", text).replace("/-", "")
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        raise ValueError("MRP is empty or not a number")
    value = float(match.group(0))
    if value < 0:
        raise ValueError("MRP cannot be negative")
    return round(value, 2)


def derive_strength(generic_name: str) -> str:
    found = [m.group(1).strip() for m in STRENGTH_IN_NAME.finditer(generic_name or "")]
    return " + ".join(dict.fromkeys(found))


def _read_csv(path: str) -> tuple[list[str], list[list[object]]]:
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = Path(path).read_text(encoding="latin-1")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [row for row in reader]
    if not rows:
        return [], []
    return [str(cell or "") for cell in rows[0]], rows[1:]


def _read_xlsx(path: str) -> tuple[list[str], list[list[object]]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover - depends on host
        raise RuntimeError(
            "Reading .xlsx needs the 'openpyxl' package. Run: pip install -r requirements.txt"
        ) from exc

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook.active
        rows = [list(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()
    if not rows:
        return [], []
    return [str(cell or "") for cell in rows[0]], rows[1:]


def read_table(path: str) -> tuple[list[str], list[list[object]]]:
    """Read the first sheet of a CSV/XLSX file as (header, data rows)."""
    suffix = Path(path).suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        return _read_xlsx(path)
    if suffix == ".xls":
        raise RuntimeError(
            "Legacy .xls files are not supported. Open the file in Excel and 'Save As' .xlsx or .csv."
        )
    return _read_csv(path)


def _locate_header(rows: list[list[object]]) -> tuple[int, dict[str, int]]:
    """Find the header row even when the sheet starts with title/blank rows."""
    best_index = -1
    best_map: dict[str, int] = {}
    for index, row in enumerate(rows[:15]):
        mapping = build_header_map(row)
        score = len(mapping)
        has_key = "drug_code" in mapping and "mrp" in mapping and "generic_name" in mapping
        if has_key and score > len(best_map):
            best_index, best_map = index, mapping
    return best_index, best_map


def load_catalog_file(path: str, version: str) -> dict:
    """Parse a real PMBJP price list into catalogue rows.

    Returns a dict with ``rows`` (tuples ready for SQLite), ``errors``,
    ``warnings``, ``header_map`` and ``preview`` (first few normalised rows).
    """
    try:
        first, rest = read_table(path)
    except Exception as exc:  # noqa: BLE001 - surfaced to the CLI
        return {
            "rows": [],
            "errors": [str(exc)],
            "warnings": [],
            "header_map": {},
            "preview": [],
        }

    all_rows = [first, *rest]
    header_index, mapping = _locate_header(all_rows)
    if header_index < 0:
        return {
            "rows": [],
            "errors": [
                "Could not find a header row. Expected columns such as "
                "'Drug Code', 'Generic Name', 'Unit Size' and 'MRP'."
            ],
            "warnings": [],
            "header_map": {},
            "preview": [],
        }

    header = all_rows[header_index]
    data = all_rows[header_index + 1 :]
    rows: list[tuple] = []
    errors: list[str] = []
    warnings: list[str] = []
    preview: list[dict] = []
    seen: set[str] = set()

    def cell(row: list[object], key: str) -> object:
        index = mapping.get(key)
        if index is None or index >= len(row):
            return ""
        return row[index]

    for offset, raw in enumerate(data, start=header_index + 2):
        if raw is None or all(str(item or "").strip() == "" for item in raw):
            continue
        if all(re.fullmatch(r"[-:\s]*", str(item or "")) for item in raw):
            continue

        code = str(cell(raw, "drug_code") or "").strip()
        name = str(cell(raw, "generic_name") or "").strip()
        if not code and not name:
            continue
        # Repeated header rows in multi-page exports (column positions can shift).
        header_like = sum(
            1 for value in raw if normalize_header(value) in HEADER_ALIASES
        )
        if header_like >= 2:
            continue

        try:
            if not code:
                raise ValueError("Drug Code is empty")
            if not name:
                raise ValueError("Generic Name is empty")
            if code in seen:
                warnings.append(f"line {offset}: duplicate drug_code {code} skipped")
                continue

            strength = str(cell(raw, "strength") or "").strip()
            if not strength:
                strength = derive_strength(name)

            explicit_pack = str(cell(raw, "pack_size") or "").strip()
            unit_size_raw = cell(raw, "unit_size")
            note = ""
            if explicit_pack:
                try:
                    pack_size = int(float(parse_money(explicit_pack)))
                except ValueError:
                    pack_size = 0
                if pack_size > 0:
                    unit_type = _unit_from_text(str(unit_size_raw or "")) or _unit_from_text(name) or "Strip"
                    if not unit_size_raw:
                        note = "pack size column used"
                else:
                    pack_size, unit_type, note = parse_unit_size(unit_size_raw or explicit_pack)
            else:
                pack_size, unit_type, note = parse_unit_size(unit_size_raw or name)

            explicit_unit = str(cell(raw, "unit_type") or "").strip()
            if explicit_unit:
                canonical = _unit_from_text(explicit_unit)
                if canonical:
                    unit_type = canonical

            if pack_size <= 0:
                raise ValueError("pack size could not be read")
            mrp = parse_money(cell(raw, "mrp"))
        except (TypeError, ValueError) as exc:
            errors.append(f"line {offset}: {exc}")
            continue

        if mrp <= 0:
            warnings.append(f"line {offset}: drug_code {code} skipped (MRP <= 0)")
            continue

        seen.add(code)
        rows.append((code, name, strength, unit_type, pack_size, mrp, version))
        if note:
            warnings.append(f"line {offset}: {note}")
        if len(preview) < 8:
            preview.append(
                {
                    "drug_code": code,
                    "generic_name": name,
                    "strength": strength,
                    "unit_type": unit_type,
                    "pack_size": pack_size,
                    "mrp": mrp,
                    "note": note,
                }
            )

    return {
        "rows": rows,
        "errors": errors,
        "warnings": warnings,
        "header_map": mapping,
        "preview": preview,
        "header_row": header_index + 1,
        "columns_in_file": [str(item or "") for item in header],
    }
