"""Deterministic matching, fuzzy suggestions and pack-size pricing.

Two clearly separated layers:

* **Deterministic matching** (used for pricing) - only an exact brand-synonym
  hit, an exact generic-name token match, or a PMBJP code the human explicitly
  confirmed in Step 2 can be priced.
* **Fuzzy suggestions** (used only to help the human) - ``difflib`` similarity
  supplies "did you mean" candidates with a confidence percentage.  A suggestion
  is never priced on its own; the user must click it, which sets
  ``confirmed_code`` and marks the row as human-confirmed.

There is no clinical or substitution logic anywhere in this module.
"""

from __future__ import annotations

import difflib
import math
import re

FORM_WORDS = {
    "tab", "tabs", "tablet", "tablets", "cap", "caps", "capsule", "capsules",
    "syp", "syrup", "susp", "suspension", "inj", "injection", "drops", "drop",
}
STRENGTH_UNIT_WORDS = {"mg", "mcg", "ml", "g", "gm", "iu"}
STOP_TOKENS = FORM_WORDS | {"ip", "bp", "usp"}

# Salt-form and release descriptors that must not make a plain input look like a
# different product. Words left over after these are treated as extra ingredients.
NON_ACTIVE_WORDS = STOP_TOKENS | STRENGTH_UNIT_WORDS | {
    "and", "with", "of", "for", "hydrochloride", "dihydrochloride", "sodium", "potassium",
    "besilate", "succinate", "tartrate", "sulphate", "sulfate", "hydrobromide", "maleate",
    "fumarate", "monohydrate", "dihydrate", "prolonged", "release", "sustained",
    "extended", "gastro", "resistance", "resistant", "enteric", "coated", "dispersible",
    "soluble", "inhalation", "respules", "suspension", "sachet", "powder", "granules",
    "gel", "cream", "ointment", "lotion", "inhaler", "oral",
}

# Dosage form implied by a word in the input; otherwise tablets/capsules win, because
# an unqualified medicine name in a prescription almost always means an oral solid.
FORM_UNIT_HINTS = (
    ("inhaler", "Inhaler"),
    ("inhalation", "Inhaler"),
    ("injection", "Vial"),
    ("vial", "Vial"),
    ("syrup", "Bottle"),
    ("suspension", "Bottle"),
    ("sachet", "Sachet"),
    ("cream", "Tube"),
    ("ointment", "Tube"),
    ("gel", "Tube"),
)
UNIT_PREFERENCE = {"Strip": 0, "Sachet": 1, "Inhaler": 2, "Bottle": 3, "Tube": 4, "Vial": 5}


def _is_extra_ingredient(token: str) -> bool:
    """True when a token names another medicine rather than a form/strength word."""
    if token.isdigit() or token in NON_ACTIVE_WORDS:
        return False
    parts = [part for part in re.split(r"[-/]", token) if part]
    if len(parts) > 1 and all(part in NON_ACTIVE_WORDS or part.isdigit() for part in parts):
        return False
    return True
STRENGTH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|ml|g|iu)\b", re.IGNORECASE)

# Fuzzy band: below this blended score a name is treated as "no close match".
FUZZY_MIN_SCORE = 0.60
FUZZY_TOKEN_FLOOR = 0.80
SUGGESTION_LIMIT = 3


def normalize(text: str | None) -> str:
    """Lower-case, unify punctuation and collapse whitespace."""
    value = (text or "").lower()
    value = value.replace("&", " and ")
    value = re.sub(r"[\u2010-\u2015\u2212]", "-", value)
    value = value.replace(",", "")
    value = re.sub(r"[^a-z0-9\s./%+-]", " ", value)
    # Split glued strengths from the official PMBJP list ("100mg" -> "100 mg")
    # so "100 mg" typed by a user matches the catalogue row's tokens exactly.
    value = re.sub(r"(?<=\d)(?=[a-z%])|(?<=[a-z%])(?=\d)", " ", value)
    value = re.sub(r"\bsr\b", "sustained release", value)
    value = re.sub(r"\ber\b", "extended release", value)
    value = re.sub(r"\bpr\b", "prolonged release", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def tokens(text: str | None) -> list[str]:
    return [t for t in normalize(text).split() if t]


def match_tokens(text: str | None) -> set[str]:
    """Tokens used for catalogue comparison (dose form and units removed)."""
    return {
        t for t in tokens(text)
        if t not in STOP_TOKENS and t not in STRENGTH_UNIT_WORDS
    }


def _strip_leading_form(parts: list[str]) -> list[str]:
    while parts and parts[0] in FORM_WORDS:
        parts = parts[1:]
    return parts


def synonym_keys(text: str | None) -> list[str]:
    """Keys to try against the brand synonym map, loosest last."""
    base = normalize(text)
    if not base:
        return []
    keys: list[str] = []
    parts = _strip_leading_form(base.split())
    candidate = " ".join(parts)
    if candidate:
        keys.append(candidate)
    # Peel a trailing strength ("dolo 650 mg" -> "dolo 650" -> "dolo"), which also
    # handles a strength supplied twice, once in the name and once in its own field.
    while parts and (parts[-1] in STRENGTH_UNIT_WORDS or parts[-1].replace(".", "", 1).isdigit()):
        parts = parts[:-1]
        candidate = " ".join(parts)
        if candidate:
            keys.append(candidate)
    if base not in keys:
        keys.insert(0, base)
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    ordered = []
    for key in keys:
        if key and key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def _strength_numbers(text: str) -> list[str]:
    return [m.group(1) for m in STRENGTH_RE.finditer(text or "")]


def _strength_mismatch(generic_name: str, query: str) -> str | None:
    """Explain a strength conflict, if any, between input and catalogue row."""
    generic_numbers = set(re.findall(r"\d+(?:\.\d+)?", generic_name))
    for number in _strength_numbers(query):
        if number not in generic_numbers:
            return (
                f"The strength {number} on the input does not appear in the PMBJP "
                "pack. A pharmacist must verify the correct strength."
            )
    return None


def _public(row: dict) -> dict:
    return {
        "drug_code": row["drug_code"],
        "generic_name": row["generic_name"],
        "strength": row["strength"],
        "unit_type": row["unit_type"],
        "pack_size": row["pack_size"],
        "mrp": float(row["mrp"]),
    }


def _phonetic_norm(text: str) -> str:
    """Collapse common Indian prescription / OCR spelling variations for fuzzy comparison."""
    s = (text or "").lower()
    s = s.replace("ph", "f").replace("ck", "k").replace("qu", "k")
    s = s.replace("y", "i").replace("z", "s")
    s = re.sub(r"([a-z])\1+", r"\1", s)
    return s


def _ratio(left: str, right: str) -> float:
    if not left or not right:
        return 0.0
    raw = difflib.SequenceMatcher(None, left, right).ratio()
    if raw >= 0.85:
        return raw
    p_left = _phonetic_norm(left)
    p_right = _phonetic_norm(right)
    if p_left and p_right:
        phonetic = difflib.SequenceMatcher(None, p_left, p_right).ratio() * 0.96
        return max(raw, phonetic)
    return raw


def _active_tokens(text: str | None) -> set[str]:
    """Tokens with dosage form, units, and salt/release descriptors removed."""
    return {t for t in tokens(text) if t not in NON_ACTIVE_WORDS}


def _token_similarity(query_tokens: set[str], candidate_tokens: set[str]) -> float:
    """How well the query tokens are covered by a catalogue name."""
    if not query_tokens or not candidate_tokens:
        return 0.0
    best: list[float] = []
    for token in query_tokens:
        t_len = len(token)
        max_diff = max(3, t_len // 2)
        best.append(
            max(
                (_ratio(token, other) for other in candidate_tokens if abs(len(other) - t_len) <= max_diff),
                default=0.0,
            )
        )
    coverage = sum(1 for score in best if score >= FUZZY_TOKEN_FLOOR) / len(query_tokens)
    return 0.5 * coverage + 0.5 * (sum(best) / len(best))


def _score(query: str, candidate: str) -> float:
    q_tokens = match_tokens(query) or set(tokens(query))
    c_tokens = match_tokens(candidate) or set(tokens(candidate))
    q_active = _active_tokens(query) or q_tokens
    c_active = _active_tokens(candidate) or c_tokens
    base_score = 0.55 * _ratio(query, candidate) + 0.45 * _token_similarity(q_tokens, c_tokens)
    # Active-ingredient comparison prevents long salt/form words ("Gastro-resistant
    # Tablets IP") from diluting a short misspelt query like "Pantoprazol 40".
    q_active_str = " ".join(sorted(q_active))
    c_active_str = " ".join(sorted(c_active))
    active_score = 0.50 * _ratio(q_active_str, c_active_str) + 0.50 * _token_similarity(q_active, c_active)
    return max(base_score, active_score)


_CATALOG_PREP_CACHE: dict[tuple, list[dict]] = {}


def _prepared_catalog(catalog: list[dict]) -> list[dict]:
    if not catalog:
        return []
    sig = (len(catalog), catalog[0].get("drug_code"), catalog[-1].get("drug_code"))
    cached = _CATALOG_PREP_CACHE.get(sig)
    if cached is not None:
        return cached
    prepared: list[dict] = []
    for row in catalog:
        generic = normalize(row["generic_name"])
        generic_bare = normalize(re.sub(STRENGTH_RE, " ", row["generic_name"]))
        prepared.append(
            {
                "row": row,
                "generic": generic,
                "generic_bare": generic_bare,
                "g_tokens": match_tokens(generic) or set(tokens(generic)),
                "g_active": _active_tokens(generic) or match_tokens(generic) or set(tokens(generic)),
                "gb_tokens": match_tokens(generic_bare) or set(tokens(generic_bare)),
                "gb_active": _active_tokens(generic_bare) or match_tokens(generic_bare) or set(tokens(generic_bare)),
            }
        )
    if len(_CATALOG_PREP_CACHE) > 4:
        _CATALOG_PREP_CACHE.clear()
    _CATALOG_PREP_CACHE[sig] = prepared
    return prepared


def _score_prepared(
    query: str,
    q_tokens: set[str],
    q_active: set[str],
    q_active_str: str,
    candidate: str,
    c_tokens: set[str],
    c_active: set[str],
) -> float:
    base_score = 0.55 * _ratio(query, candidate) + 0.45 * _token_similarity(q_tokens, c_tokens)
    c_active_str = " ".join(sorted(c_active))
    active_score = 0.50 * _ratio(q_active_str, c_active_str) + 0.50 * _token_similarity(q_active, c_active)
    return max(base_score, active_score)


def suggest(
    name: str,
    strength: str,
    catalog: list[dict],
    synonyms: list[dict],
    limit: int = SUGGESTION_LIMIT,
) -> list[dict]:
    """Closest catalogue products for a possibly-misspelt input, best first.

    Returns ``confidence`` as an integer percentage and never claims certainty:
    the maximum for a non-exact suggestion is 99%.
    """
    base = normalize(name)
    if not base:
        return []
    strength_norm = normalize(strength)
    full = f"{base} {strength_norm}" if strength_norm and strength_norm not in base else base

    by_code = {row["drug_code"]: row for row in catalog}
    scored: dict[str, dict] = {}

    def consider(row: dict, score: float, brand: str | None = None) -> None:
        current = scored.get(row["drug_code"])
        if current is None or score > current["score"]:
            scored[row["drug_code"]] = {"row": row, "score": score, "brand": brand}

    full_tokens = match_tokens(full) or set(tokens(full))
    full_active = _active_tokens(full) or full_tokens
    full_active_str = " ".join(sorted(full_active))

    base_tokens = match_tokens(base) or set(tokens(base))
    base_active = _active_tokens(base) or base_tokens
    base_active_str = " ".join(sorted(base_active))

    for item in _prepared_catalog(catalog):
        score = max(
            _score_prepared(full, full_tokens, full_active, full_active_str, item["generic"], item["g_tokens"], item["g_active"]),
            _score_prepared(base, base_tokens, base_active, base_active_str, item["generic_bare"], item["gb_tokens"], item["gb_active"]),
        )
        if full != base:
            score = max(
                score,
                _score_prepared(base, base_tokens, base_active, base_active_str, item["generic"], item["g_tokens"], item["g_active"]),
            )
        consider(item["row"], score)

    for syn in synonyms:
        row = by_code.get(syn["drug_code"])
        if row is None:
            continue
        brand = normalize(syn["brand_name"])
        consider(row, max(_score(base, brand), _score(full, brand)), syn["brand_name"])

    results: list[dict] = []
    for entry in scored.values():
        if entry["score"] < FUZZY_MIN_SCORE:
            continue
        warning = _strength_mismatch(entry["row"]["generic_name"], full)
        confidence = int(round(min(entry["score"], 0.99) * 100))
        results.append(
            {
                **_public(entry["row"]),
                "confidence": confidence,
                "matched_brand": entry["brand"] or "",
                "strength_warning": warning or "",
            }
        )

    results.sort(key=lambda item: (-item["confidence"], item["drug_code"]))
    return results[: max(1, limit)]


def match_one(
    name: str,
    strength: str,
    catalog: list[dict],
    synonyms: list[dict],
    confirmed_code: str | None = None,
) -> dict:
    """Match a single input line. Deterministic only, unless a human confirmed a code."""
    display_name = (name or "").strip()
    base_name = normalize(display_name)
    strength_norm = normalize(strength)
    # Avoid appending a strength the name already carries ("Dolo 650" + "650 mg").
    if strength_norm and strength_norm not in base_name:
        query = f"{base_name} {strength_norm}"
    else:
        query = base_name

    synonym_index: dict[str, list[dict]] = {}
    for syn in synonyms:
        synonym_index.setdefault(normalize(syn["brand_name"]), []).append(syn)
    by_code: dict[str, dict] = {row["drug_code"]: row for row in catalog}

    def unmatched(reason: str, candidates: list[dict] | None = None) -> dict:
        return {
            "input_name": display_name,
            "status": "needs_verification",
            "reason": reason,
            "candidates": candidates or [],
            "suggestions": suggest(display_name, strength, catalog, synonyms),
        }

    if not query:
        return unmatched("The medicine name is empty.")

    # 0) A product the human explicitly picked in Step 2. This is the ONLY way a
    # fuzzy suggestion can become a priced item.
    confirmed = (confirmed_code or "").strip()
    if confirmed:
        row = by_code.get(confirmed)
        if row is None:
            return unmatched(
                "The confirmed PMBJP code is not in this catalogue version. Please choose the product again."
            )
        mismatch = _strength_mismatch(row["generic_name"], query)
        if mismatch:
            return unmatched(mismatch, [_public(row)])
        approx_priv = None
        for key in synonym_keys(query):
            for hit in synonym_index.get(key, []):
                if hit.get("drug_code") == confirmed and hit.get("approx_private_unit_mrp") is not None:
                    approx_priv = float(hit["approx_private_unit_mrp"])
                    break
            if approx_priv is not None:
                break
        return {
            "input_name": display_name,
            "status": "matched",
            "match_method": "human_confirmed",
            "matched_brand": "",
            "confidence": 100,
            "approx_private_unit_mrp": approx_priv,
            **_public(row),
        }

    # 1) Brand synonym lookup (strict, then progressively looser keys).
    for key in synonym_keys(query):
        hits = synonym_index.get(key, [])
        codes = {hit["drug_code"] for hit in hits}
        if len(codes) == 1:
            code = next(iter(codes))
            row = by_code.get(code)
            if row is None:
                codes = set()
                break
            mismatch = _strength_mismatch(row["generic_name"], query)
            if mismatch:
                return unmatched(mismatch, [_public(row)])
            approx_priv = next(
                (
                    float(hit["approx_private_unit_mrp"])
                    for hit in hits
                    if hit.get("approx_private_unit_mrp") is not None
                ),
                None,
            )
            return {
                "input_name": display_name,
                "status": "matched",
                "match_method": "brand_synonym",
                "matched_brand": hits[0]["brand_name"],
                "confidence": 100,
                "approx_private_unit_mrp": approx_priv,
                **_public(row),
            }
        if len(codes) > 1:
            return unmatched(
                "This brand name maps to more than one PMBJP product. Please confirm the item.",
                [_public(by_code[c]) for c in sorted(codes) if c in by_code],
            )

    # 1b) Token-containment synonym match, which tolerates strengths written in
    # several formats ("Montair LC 10 mg/5 mg" -> "Montair LC").
    query_tokens = set(tokens(query))
    synonym_scores: dict[str, tuple[int, list[dict]]] = {}
    for syn in synonyms:
        syn_tokens = set(tokens(syn["brand_name"]))
        if not syn_tokens or not syn_tokens.issubset(query_tokens):
            continue
        extra = len(query_tokens - syn_tokens)
        code = syn["drug_code"]
        current = synonym_scores.get(code)
        if current is None or extra < current[0]:
            synonym_scores[code] = (extra, [syn])
        elif extra == current[0]:
            current[1].append(syn)

    if synonym_scores:
        best_extra = min(score[0] for score in synonym_scores.values())
        best_codes = [code for code, score in synonym_scores.items() if score[0] == best_extra]
        if len(best_codes) == 1:
            code = best_codes[0]
            row = by_code.get(code)
            if row is not None:
                mismatch = _strength_mismatch(row["generic_name"], query)
                if mismatch:
                    return unmatched(mismatch, [_public(row)])
                hits_1b = synonym_scores[code][1]
                approx_priv = next(
                    (
                        float(hit["approx_private_unit_mrp"])
                        for hit in hits_1b
                        if hit.get("approx_private_unit_mrp") is not None
                    ),
                    None,
                )
                return {
                    "input_name": display_name,
                    "status": "matched",
                    "match_method": "brand_synonym",
                    "matched_brand": hits_1b[0]["brand_name"],
                    "confidence": 100,
                    "approx_private_unit_mrp": approx_priv,
                    **_public(row),
                }
        elif len(best_codes) > 1:
            return unmatched(
                "This name matches more than one PMBJP product. Please confirm the item.",
                [_public(by_code[c]) for c in sorted(best_codes) if c in by_code],
            )

    # 2) Exact / token-based generic catalogue lookup.
    q_tokens = match_tokens(query)
    if not q_tokens:
        return unmatched("Not enough detail to match a PMBJP product.")

    scored: list[tuple[int, dict]] = []
    for row in catalog:
        row_tokens = match_tokens(row["generic_name"])
        if q_tokens.issubset(row_tokens):
            scored.append((len(row_tokens - q_tokens), row))

    if not scored:
        suggestions = suggest(display_name, strength, catalog, synonyms)
        if suggestions:
            return unmatched(
                "No exact PMBJP match. A close catalogue suggestion is shown — "
                "confirm it only if your pharmacist agrees it is the same medicine.",
                [suggestions[0]],
            )
        return unmatched("No PMBJP catalogue item could be matched to this name.")

    form_units = {unit for word, unit in FORM_UNIT_HINTS if word in q_tokens}

    def rank(pair: tuple[int, dict]) -> tuple[int, int, str]:
        extra, row = pair
        unit = row.get("unit_type") or ""
        if form_units:
            penalty = 0 if unit in form_units else 1
        else:
            penalty = UNIT_PREFERENCE.get(unit, 3)
        return (penalty, extra, row["drug_code"])

    scored.sort(key=rank)
    best_penalty, best_extra = rank(scored[0])[0], scored[0][0]
    best = [row for extra, row in scored if extra == best_extra and rank((extra, row))[0] == best_penalty]
    if len(best) > 1:
        return unmatched(
            "Several PMBJP products could fit this name. Please confirm which one was prescribed.",
            [_public(row) for row in best],
        )

    row = best[0]
    mismatch = _strength_mismatch(row["generic_name"], query)
    if mismatch:
        return unmatched(mismatch, [_public(row)])

    # A catalogue row may be a combination product. If it carries medicines the
    # input never mentioned, it is not the same product and must not be priced.
    extra_ingredients = {
        token
        for token in match_tokens(row["generic_name"]) - q_tokens
        if _is_extra_ingredient(token)
    }
    if extra_ingredients:
        return unmatched(
            "This PMBJP product also contains other medicines ("
            + ", ".join(sorted(extra_ingredients))
            + "). Confirm it only if the prescription includes them.",
            [_public(row)],
        )

    return {
        "input_name": display_name,
        "status": "matched",
        "match_method": "generic_name",
        "confidence": 100,
        **_public(row),
    }


def _extract_strength_label(generic_name: str) -> str:
    matches = STRENGTH_RE.findall(generic_name or "")
    if not matches:
        return ""
    parts: list[str] = []
    for num, unit in matches:
        label = f"{num} {unit.lower()}"
        if label not in parts:
            parts.append(label)
    return " + ".join(parts)


def _active_salt_key(name: str, catalog: list[dict], synonyms: list[dict], drug_code: str = "") -> set[str]:
    by_code = {r["drug_code"]: r for r in catalog}
    def clean_salt(text: str) -> set[str]:
        bare = re.sub(STRENGTH_RE, " ", text or "")
        return {t for t in _active_tokens(bare) if not t.replace(".", "", 1).isdigit()}

    if drug_code and drug_code in by_code:
        return clean_salt(by_code[drug_code]["generic_name"])
    for key in synonym_keys(name):
        for syn in synonyms:
            if normalize(syn["brand_name"]) == key and syn["drug_code"] in by_code:
                return clean_salt(by_code[syn["drug_code"]]["generic_name"])
    return clean_salt(name)


def available_strengths_for(name: str, catalog: list[dict], synonyms: list[dict]) -> list[str]:
    """Return distinct PMBJP strengths available for the medicine's active salt."""
    salt_tokens = _active_salt_key(name, catalog, synonyms)
    if not salt_tokens:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for item in _prepared_catalog(catalog):
        c_active = {t for t in item["gb_active"] if not t.replace(".", "", 1).isdigit()}
        if not c_active:
            continue
        if salt_tokens.issubset(c_active) or c_active.issubset(salt_tokens):
            label = _extract_strength_label(item["row"]["generic_name"])
            if label and label not in seen:
                seen.add(label)
                found.append(label)
    def _sort_key(s: str) -> float:
        m = re.search(r"\d+(?:\.\d+)?", s)
        return float(m.group(0)) if m else 9999.0
    found.sort(key=_sort_key)
    return found[:12]


def find_substitutes(
    name: str,
    drug_code: str,
    catalog: list[dict],
    synonyms: list[dict],
    limit: int = 8,
) -> list[dict]:
    """Return PMBJP generic substitutes sharing the same active salt, sorted by unit price."""
    salt_tokens = _active_salt_key(name, catalog, synonyms, drug_code=drug_code)
    if not salt_tokens:
        # Fuzzy fallback if the medicine name had a spelling mistake
        top = suggest(name, "", catalog, synonyms, limit=1)
        if top:
            salt_tokens = _active_tokens(re.sub(STRENGTH_RE, " ", top[0]["generic_name"]))
    if not salt_tokens:
        return []

    matches: list[dict] = []
    for item in _prepared_catalog(catalog):
        row = item["row"]
        if drug_code and row["drug_code"] == drug_code:
            continue
        c_active = {t for t in item["gb_active"] if not t.replace(".", "", 1).isdigit()}
        if not c_active:
            continue
        if salt_tokens == c_active or (len(salt_tokens) >= 1 and salt_tokens.issubset(c_active)):
            pack_size = max(1, int(row.get("pack_size") or 1))
            mrp = float(row.get("mrp") or 0)
            matches.append(
                {
                    **_public(row),
                    "extracted_strength": _extract_strength_label(row["generic_name"]),
                    "per_unit_rate": round(mrp / pack_size, 2),
                }
            )
    matches.sort(key=lambda r: (r["per_unit_rate"], r["mrp"], r["drug_code"]))
    return matches[: max(1, limit)]


def preview(items: list[dict], catalog: list[dict], synonyms: list[dict]) -> list[dict]:
    """Step 2 live check: what would this row match, and how sure are we?"""
    rows: list[dict] = []
    for index, item in enumerate(items):
        name = str(item.get("name", "") or "").strip()
        strength = str(item.get("strength", "") or "").strip()
        confirmed = str(item.get("confirmed_code", "") or "").strip()
        if not name:
            rows.append(
                {"index": index, "input_name": "", "status": "empty", "best": None, "alternatives": []}
            )
            continue
        match = match_one(name, strength, catalog, synonyms, confirmed_code=confirmed)
        avail_strengths = available_strengths_for(name, catalog, synonyms)
        if match["status"] == "matched":
            best = {key: value for key, value in match.items() if key != "input_name"}
            rows.append(
                {
                    "index": index,
                    "input_name": name,
                    "status": "confirmed" if match["match_method"] == "human_confirmed" else "matched",
                    "best": best,
                    "alternatives": [],
                    "available_strengths": avail_strengths,
                }
            )
            continue
        suggestions = match.get("suggestions") or []
        if not avail_strengths and suggestions:
            avail_strengths = available_strengths_for(suggestions[0]["generic_name"], catalog, synonyms)
        rows.append(
            {
                "index": index,
                "input_name": name,
                "status": "suggested" if suggestions else "none",
                "reason": match.get("reason", ""),
                "best": suggestions[0] if suggestions else None,
                "alternatives": suggestions[1:],
                "available_strengths": avail_strengths,
            }
        )
    return rows


def price_item(match: dict, requested_qty: int) -> dict:
    """Pack-size normalisation for one matched item."""
    pack_size = int(match["pack_size"])
    mrp = float(match["mrp"])
    qty = max(int(requested_qty), 1)
    per_unit = round(mrp / pack_size, 4)
    subtotal = round(per_unit * qty, 2)
    packs_needed = math.ceil(qty / pack_size)

    raw_priv = match.get("approx_private_unit_mrp")
    approx_priv_unit: float | None = None
    approx_priv_subtotal: float | None = None
    if raw_priv is not None:
        try:
            val = float(raw_priv)
            if val > 0:
                approx_priv_unit = round(val, 2)
                approx_priv_subtotal = round(approx_priv_unit * qty, 2)
        except (TypeError, ValueError):
            pass

    return {
        **match,
        "requested_qty": qty,
        "per_unit_rate": per_unit,
        "packs_needed": packs_needed,
        "full_pack_cost": round(mrp * packs_needed, 2),
        "line_subtotal": subtotal,
        "approx_private_unit_mrp": approx_priv_unit,
        "approx_private_subtotal": approx_priv_subtotal,
    }


def calculate(items: list[dict], catalog: list[dict], synonyms: list[dict]) -> dict:
    """Run the full estimate for confirmed human-reviewed items."""
    matched: list[dict] = []
    unmatched: list[dict] = []

    for index, item in enumerate(items):
        name = str(item.get("name", "")).strip()
        strength = str(item.get("strength", "") or "").strip()
        confirmed = str(item.get("confirmed_code", "") or "").strip()
        try:
            qty = int(item.get("quantity", 1))
        except (TypeError, ValueError):
            qty = 1
        qty = min(max(qty, 1), 10000)

        match = match_one(name, strength, catalog, synonyms, confirmed_code=confirmed)
        if match["status"] == "matched":
            matched.append({**price_item(match, qty), "input_index": index})
        else:
            unmatched.append(
                {
                    "input_index": index,
                    "input_name": name or "(blank row)",
                    "requested_qty": qty,
                    "reason": match["reason"],
                    "candidates": match["candidates"],
                    "suggestions": match.get("suggestions", []),
                }
            )

    total = round(sum(row["line_subtotal"] for row in matched), 2)
    estimated_private_parts = [
        row["approx_private_subtotal"]
        for row in matched
        if row.get("approx_private_subtotal") is not None
    ]
    estimated_private_total = (
        round(sum(estimated_private_parts), 2) if estimated_private_parts else None
    )
    return {
        "matched": matched,
        "unmatched": unmatched,
        "total": total,
        "estimated_private_total": estimated_private_total,
        "matched_count": len(matched),
        "unmatched_count": len(unmatched),
    }
