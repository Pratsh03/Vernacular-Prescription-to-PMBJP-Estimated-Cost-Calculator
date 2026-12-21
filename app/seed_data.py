"""Seed data for the PMBJP catalogue and the brand-name synonym map.

If the official price list (``data/pmbjp_product_list.csv``) is present, a new
database is seeded from it (version ``PMBJP-2026-v2``) and brands are mapped by
``data/brand_synonyms.csv``.  The small built-in demo catalogue below
(``PMBJP-2026-v1``) is only a fallback for a checkout without the official file.

Safety note: brand names are mapped to generic PMBJP products ONLY so that a
cost estimate can be produced.  Nothing here is a substitution recommendation.
"""

from __future__ import annotations

import csv

from app.catalog_import import load_catalog_file
from app.database import PROJECT_ROOT, get_conn

CATALOG_VERSION = "PMBJP-2026-v1"
OFFICIAL_VERSION = "PMBJP-2026-v2"
OFFICIAL_LIST = PROJECT_ROOT / "data" / "pmbjp_product_list.csv"
OFFICIAL_SYNONYMS = PROJECT_ROOT / "data" / "brand_synonyms.csv"

# (drug_code, generic_name, strength, unit_type, pack_size, mrp)
CATALOG: list[tuple[str, str, str, str, int, float]] = [
    ("1001", "Paracetamol Tablets IP 650 mg", "650 mg", "Strip", 10, 5.50),
    ("1002", "Paracetamol Tablets IP 500 mg", "500 mg", "Strip", 15, 4.80),
    ("1003", "Paracetamol Syrup 125 mg/5 ml", "125 mg/5 ml", "Bottle", 1, 28.00),
    ("1004", "Ibuprofen Tablets IP 400 mg", "400 mg", "Strip", 10, 8.00),
    ("1005", "Diclofenac Sodium 50 mg + Paracetamol 325 mg Tablets", "50 mg + 325 mg", "Strip", 10, 20.00),
    ("1006", "Amoxicillin Capsules IP 500 mg", "500 mg", "Strip", 10, 48.00),
    ("1007", "Amoxicillin 500 mg + Clavulanic Acid 125 mg Tablets", "500 mg + 125 mg", "Strip", 10, 120.00),
    ("1008", "Azithromycin Tablets IP 500 mg", "500 mg", "Strip", 3, 27.00),
    ("1009", "Cetirizine Tablets IP 10 mg", "10 mg", "Strip", 10, 6.00),
    ("1010", "Montelukast 10 mg + Levocetirizine 5 mg Tablets", "10 mg + 5 mg", "Strip", 10, 42.00),
    ("1011", "Pantoprazole Tablets IP 40 mg", "40 mg", "Strip", 15, 26.00),
    ("1012", "Pantoprazole 40 mg + Domperidone 30 mg Capsules (SR)", "40 mg + 30 mg", "Strip", 10, 45.00),
    ("1013", "Omeprazole Capsules IP 20 mg", "20 mg", "Strip", 10, 14.00),
    ("1014", "Domperidone Tablets IP 10 mg", "10 mg", "Strip", 10, 12.00),
    ("1015", "Rabeprazole 20 mg + Domperidone 30 mg Capsules (SR)", "20 mg + 30 mg", "Strip", 10, 60.00),
    ("1016", "Metformin Hydrochloride Tablets IP 500 mg", "500 mg", "Strip", 15, 12.00),
    ("1017", "Metformin Hydrochloride SR Tablets 1000 mg", "1000 mg", "Strip", 15, 20.00),
    ("1018", "Glimepiride 2 mg + Metformin Hydrochloride 500 mg Tablets", "2 mg + 500 mg", "Strip", 10, 38.00),
    ("1019", "Glimepiride Tablets IP 1 mg", "1 mg", "Strip", 10, 14.00),
    ("1020", "Telmisartan Tablets IP 40 mg", "40 mg", "Strip", 10, 21.00),
    ("1021", "Telmisartan 40 mg + Amlodipine 5 mg Tablets", "40 mg + 5 mg", "Strip", 10, 30.00),
    ("1022", "Amlodipine Tablets IP 5 mg", "5 mg", "Strip", 10, 9.00),
    ("1023", "Losartan Potassium Tablets IP 50 mg", "50 mg", "Strip", 10, 20.00),
    ("1024", "Ramipril Tablets IP 5 mg", "5 mg", "Strip", 10, 18.00),
    ("1025", "Metoprolol Succinate ER Tablets 50 mg", "50 mg", "Strip", 10, 25.00),
    ("1026", "Atorvastatin Tablets IP 10 mg", "10 mg", "Strip", 15, 24.00),
    ("1027", "Atorvastatin Tablets IP 20 mg", "20 mg", "Strip", 15, 36.00),
    ("1028", "Aspirin Tablets IP 75 mg", "75 mg", "Strip", 14, 5.00),
    ("1029", "Clopidogrel Tablets IP 75 mg", "75 mg", "Strip", 10, 30.00),
    ("1030", "Calcium Carbonate 500 mg + Vitamin D3 250 IU Tablets", "500 mg + 250 IU", "Strip", 15, 28.00),
    ("1031", "Ferrous Ascorbate 100 mg + Folic Acid 1.5 mg Tablets", "100 mg + 1.5 mg", "Strip", 10, 22.00),
    ("1032", "Levothyroxine Sodium Tablets IP 50 mcg", "50 mcg", "Bottle", 100, 45.00),
    ("1033", "Oral Rehydration Salts (ORS) Powder 21.8 g", "21.8 g", "Sachet", 1, 6.50),
    ("1034", "Dextromethorphan 10 mg + Chlorpheniramine 4 mg Cough Syrup 100 ml", "10 mg + 4 mg/5 ml", "Bottle", 1, 32.00),
    ("1035", "Salbutamol Inhaler 100 mcg (200 doses)", "100 mcg", "Inhaler", 200, 110.00),
    ("1036", "Multivitamin and Multimineral Tablets", "-", "Strip", 10, 18.00),
    ("1037", "Vitamin D3 60,000 IU Sachet", "60000 IU", "Sachet", 4, 30.00),
    ("1038", "Albendazole Tablets IP 400 mg", "400 mg", "Strip", 1, 8.00),
    ("1039", "Ciprofloxacin Tablets IP 500 mg", "500 mg", "Strip", 10, 30.00),
    ("1040", "Ondansetron Tablets IP 4 mg", "4 mg", "Strip", 10, 10.00),
]

# (brand_name, drug_code, note)
SYNONYMS: list[tuple[str, str, str]] = [
    ("Dolo 650", "1001", "Paracetamol 650 mg"),
    ("Dolo 500", "1002", "Paracetamol 500 mg"),
    ("Calpol 650", "1001", "Paracetamol 650 mg"),
    ("Crocin 500", "1002", "Paracetamol 500 mg"),
    ("Combiflam", "1005", "Diclofenac + Paracetamol"),
    ("Augmentin 625", "1007", "Amoxicillin + Clavulanic Acid"),
    ("Clavam 625", "1007", "Amoxicillin + Clavulanic Acid"),
    ("Azithral 500", "1008", "Azithromycin 500 mg"),
    ("Azee 500", "1008", "Azithromycin 500 mg"),
    ("Pan-D", "1012", "Pantoprazole + Domperidone"),
    ("Pan 40", "1011", "Pantoprazole 40 mg"),
    ("Pantop 40", "1011", "Pantoprazole 40 mg"),
    ("Telma 40", "1020", "Telmisartan 40 mg"),
    ("Telma AM", "1021", "Telmisartan + Amlodipine"),
    ("Amlong 5", "1022", "Amlodipine 5 mg"),
    ("Stamlo 5", "1022", "Amlodipine 5 mg"),
    ("Glycomet GP2", "1018", "Glimepiride 2 mg + Metformin 500 mg"),
    ("Glycomet 500", "1016", "Metformin 500 mg"),
    ("Atorva 10", "1026", "Atorvastatin 10 mg"),
    ("Atorva 20", "1027", "Atorvastatin 20 mg"),
    ("Ecosprin 75", "1028", "Aspirin 75 mg"),
    ("Montair LC", "1010", "Montelukast + Levocetirizine"),
    ("Shelcal 500", "1030", "Calcium + Vitamin D3"),
    ("Cetzine 10", "1009", "Cetirizine 10 mg"),
    ("Thyronorm 50", "1032", "Levothyroxine 50 mcg"),
    ("Eltroxin 50", "1032", "Levothyroxine 50 mcg"),
    ("Omez 20", "1013", "Omeprazole 20 mg"),
    ("Razo 20", "1015", "Rabeprazole + Domperidone"),
    ("Met XL 50", "1025", "Metoprolol Succinate ER 50 mg"),
    ("Asthalin Inhaler", "1035", "Salbutamol inhaler"),
    ("Vomikind 4", "1040", "Ondansetron 4 mg"),
]


def _seed_from_official_list(conn) -> dict | None:
    """Import the bundled official PMBJP list plus the verified brand map."""
    if not OFFICIAL_LIST.exists():
        return None
    result = load_catalog_file(str(OFFICIAL_LIST), OFFICIAL_VERSION)
    rows = result.get("rows") or []
    if not rows:
        return None

    conn.executemany(
        "INSERT OR IGNORE INTO pmbjp_catalog "
        "(drug_code, generic_name, strength, unit_type, pack_size, mrp, catalog_version) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )

    synonyms: list[tuple[str, str, str, float | None]] = []
    if OFFICIAL_SYNONYMS.exists():
        with open(OFFICIAL_SYNONYMS, newline="", encoding="utf-8-sig") as handle:
            for raw in csv.DictReader(handle):
                brand = (raw.get("brand_name") or "").strip()
                code = (raw.get("drug_code") or "").strip()
                raw_priv = (raw.get("approx_private_unit_mrp") or "").strip()
                priv_mrp: float | None = None
                if raw_priv:
                    try:
                        val = float(raw_priv)
                        if val >= 0:
                            priv_mrp = round(val, 2)
                    except ValueError:
                        priv_mrp = None
                if brand and code:
                    synonyms.append((brand, code, (raw.get("note") or "").strip(), priv_mrp))
        conn.executemany(
            "INSERT OR IGNORE INTO brand_synonyms (brand_name, drug_code, note, approx_private_unit_mrp) "
            "VALUES (?, ?, ?, ?)",
            synonyms,
        )

    conn.commit()
    count = conn.execute("SELECT COUNT(*) AS n FROM pmbjp_catalog").fetchone()["n"]
    return {
        "seeded": True,
        "catalog_rows": count,
        "synonyms": len(synonyms),
        "catalog_version": OFFICIAL_VERSION,
    }


def seed_if_empty(catalog_version: str = CATALOG_VERSION) -> dict:
    """Seed the official list when available, else the built-in demo catalogue."""
    with get_conn() as conn:
        existing = conn.execute("SELECT COUNT(*) AS n FROM pmbjp_catalog").fetchone()["n"]
        if existing:
            return {"seeded": False, "catalog_rows": existing}

        official = _seed_from_official_list(conn)
        if official:
            return official

        conn.executemany(
            "INSERT OR IGNORE INTO pmbjp_catalog "
            "(drug_code, generic_name, strength, unit_type, pack_size, mrp, catalog_version) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(*row, catalog_version) for row in CATALOG],
        )
        conn.executemany(
            "INSERT OR IGNORE INTO brand_synonyms (brand_name, drug_code, note) VALUES (?, ?, ?)",
            SYNONYMS,
        )
        conn.commit()
        count = conn.execute("SELECT COUNT(*) AS n FROM pmbjp_catalog").fetchone()["n"]

    return {"seeded": True, "catalog_rows": count}
