"""Turn prescription OCR text (or pasted text) into editable line items.

Only the text the user confirms is used for pricing.  Parsing is intentionally
conservative: quantities that cannot be read are set to 1 and the human is
asked to confirm every row before any estimate is produced.
"""

from __future__ import annotations

import difflib
import re

from app.database import DB_PATH, get_conn
from app.matching import NON_ACTIVE_WORDS, normalize

NUMBER = r"\d{1,4}"
FREQ_RE = re.compile(r"\b([0-2])\s*[-\u2013]\s*([0-2])\s*[-\u2013]\s*([0-2])\b")
FREQ_CODE_RE = re.compile(r"\b(OD|BD|BID|TDS|TID|QID|HS|SOS|PRN|STAT)\b", re.IGNORECASE)
DAYS_RE = re.compile(r"(?:\b(?:x|\u00d7|for)\s*)?(\d{1,3})\s*days?\b", re.IGNORECASE)
QTY_LABEL_RE = re.compile(r"\b(?:qty|quantity)\s*[:\-]?\s*" + NUMBER + r"\b", re.IGNORECASE)
QTY_WORD_RE = re.compile(
    r"\b" + NUMBER + r"\s*(?:tabs?|tablets?|caps?|capsules?|pcs|pieces?|units?|sachets?|bottles?|strips?)\b",
    re.IGNORECASE,
)
QTY_X_RE = re.compile(r"[x\u00d7]\s*" + NUMBER + r"\b", re.IGNORECASE)
QTY_LABEL_NUM_RE = re.compile(r"\b(?:qty|quantity)\s*[:\-]?\s*(" + NUMBER + r")\b", re.IGNORECASE)
QTY_WORD_NUM_RE = re.compile(
    r"\b(" + NUMBER + r")\s*(?:tabs?|tablets?|caps?|capsules?|pcs|pieces?|units?|sachets?|bottles?|strips?)\b",
    re.IGNORECASE,
)
QTY_X_NUM_RE = re.compile(r"[x\u00d7]\s*(" + NUMBER + r")\b", re.IGNORECASE)

FORM_PREFIX_RE = re.compile(
    r"^(?:tab|tabs|tablet|tablets|cap|caps|capsule|capsules|syp|syrup|inj|injection|"
    r"susp|suspension|drops?|gel|cream|oint|ointment|inhaler|sachet)\b[\.:]?\s*",
    re.IGNORECASE,
)
NUMBERING_RE = re.compile(r"^\s*\d{1,3}\s*[\.\)]\s*")
STRENGTH_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*(?:mg|mcg|ml|gm|g|iu|%)(?:\s*/\s*\d+(?:\.\d+)?\s*ml)?)",
    re.IGNORECASE,
)

# Trailing timing/frequency instructions to strip from parsed medicine names.
TIMING_PHRASE_RE = re.compile(
    r"\b(?:"
    r"(?:after|before|with)\s+(?:food|meals?|breakfast|lunch|dinner|water|milk)"
    r"|empty\s+stomach"
    r"|(?:once|twice|thrice)\s+(?:daily|a\s+day)"
    r"|every\s+\d{1,2}\s*(?:hrs?|hours?)"
    r"|(?:at\s+)?(?:bedtime|night|morning|evening|noon)"
    r"|as\s+(?:needed|directed|required)"
    r"|daily|alt\.?\s*days?"
    r")\b",
    re.IGNORECASE,
)

# Noise lines: contact details, dates, Indian PIN codes, emails/URLs, and
# clinical/hospital header & footer text.
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b[a-z0-9-]+\.(?:com|in|org|net|co\.in|gov\.in)\b", re.IGNORECASE)
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4,6}"
)
DATE_RE = re.compile(
    r"\b(?:\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}|\d{4}[\/\-.]\d{1,2}[\/\-.]\d{1,2}"
    r"|\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*[\s,]+\d{2,4}"
    r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?[\s,]+\d{2,4})\b",
    re.IGNORECASE,
)
PIN_CODE_RE = re.compile(r"\b[1-9]\d{5}\b")

NOISE_KEYWORD_RE = re.compile(
    r"(?:^\s*dr\.?\b|(?<!\w)dr\.(?!\w)|"
    r"\b(?:hospital|clinic|medical|pharmacy|doctor|patient|name|age|gender|sex|date|"
    r"reg(?:istration)?|diagnosis|advice|signature|address|phone|mobile|tel|helpline|"
    r"email|website|prescription|chief\s+complaint|follow[\s-]?up|vitals|uhid|opd|ipd|"
    r"mbbs|bams|bhms|bds|mds|m\.?d\.?|timings?|consultation|sample|"
    r"road|street|nagar|layout|sector|colony|avenue|pincode|pin\s*code)\b)",
    re.IGNORECASE,
)

# Pharmaceutical cues required if a line does not match a known DB brand/generic token.
PHARMA_CUE_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*(?:mg|mcg|ml|gm|g|iu)\b"
    r"|\d+(?:\.\d+)?\s*%"
    r"|\b(?:tab|tabs|tablet|tablets|cap|caps|capsule|capsules|"
    r"syp|syrup|inj|injection|gel|drops?|susp|suspension|cream|ointment|inhaler|sachet)\b"
    r"|\b(?:[0-2]\s*[-\u2013]\s*[0-2]\s*[-\u2013]\s*[0-2]|OD|BD|BID|TDS|TID|QID|HS|SOS)\b)",
    re.IGNORECASE,
)

NON_DRUG_WORDS = {
    "medical", "surgical", "syringe", "glove", "gloves", "mask", "cotton",
    "bandage", "thermometer", "vaporizer", "meter", "strip", "needle", "pen",
    "water", "plain", "normal", "adult", "child", "junior", "plus", "forte",
    "gold", "baby", "liquid", "extra", "super", "mini", "care", "health",
}

FREQ_MULTIPLIERS = {
    "OD": 1,
    "HS": 1,
    "BD": 2,
    "BID": 2,
    "TDS": 3,
    "TID": 3,
    "QID": 4,
}

_DB_CACHE: dict[str, object] = {"sig": None, "brands": set(), "tokens": set()}


def _known_db_terms() -> tuple[set[str], set[str]]:
    """Return cached (normalized_brand_names, active_generic_or_brand_tokens) from pmbjp.db."""
    try:
        if not DB_PATH.exists():
            return set(), set()
        stat = DB_PATH.stat()
        sig = (str(DB_PATH), stat.st_mtime_ns, stat.st_size)
        if _DB_CACHE["sig"] == sig:
            return _DB_CACHE["brands"], _DB_CACHE["tokens"]

        brands: set[str] = set()
        tokens: set[str] = set()
        with get_conn() as conn:
            for (brand,) in conn.execute("SELECT brand_name FROM brand_synonyms"):
                norm_brand = normalize(brand)
                if len(norm_brand) >= 3:
                    brands.add(norm_brand)
                    for tok in norm_brand.split():
                        if len(tok) >= 3 and not tok.isdigit() and tok not in NON_ACTIVE_WORDS and tok not in NON_DRUG_WORDS:
                            tokens.add(tok)
            for (generic,) in conn.execute("SELECT generic_name FROM pmbjp_catalog WHERE mrp > 0"):
                for tok in normalize(generic).split():
                    if len(tok) >= 4 and not tok.isdigit() and tok not in NON_ACTIVE_WORDS and tok not in NON_DRUG_WORDS:
                        tokens.add(tok)

        _DB_CACHE["sig"] = sig
        _DB_CACHE["brands"] = brands
        _DB_CACHE["tokens"] = tokens
        return brands, tokens
    except Exception:
        return set(), set()


def _matches_known_db_item(line: str) -> bool:
    brands, tokens = _known_db_terms()
    if not brands and not tokens:
        return False
    norm = normalize(line)
    if not norm:
        return False
    if any(re.search(rf"(?<!\w){re.escape(brand)}(?!\w)", norm) for brand in brands):
        return True
    line_tokens = {t for t in norm.split() if len(t) >= 3 and not t.isdigit()}
    if line_tokens & tokens:
        return True
    # Fuzzy fallback so a single misspelt medicine name (e.g. "Paracetmol",
    # "Metformn", "Augmntin") is still extracted rather than silently dropped.
    alpha_tokens = [t for t in line_tokens if len(t) >= 4 and t.isalpha()]
    for tok in alpha_tokens:
        t_len = len(tok)
        for db_tok in tokens:
            if abs(len(db_tok) - t_len) > 3:
                continue
            if difflib.SequenceMatcher(None, tok, db_tok).ratio() >= 0.75:
                return True
    return False


def _is_phone_line(line: str) -> bool:
    for match in PHONE_RE.finditer(line):
        digits = re.sub(r"\D", "", match.group(0))
        if len(digits) >= 7:
            return True
    return False


def _is_noise_line(line: str) -> bool:
    if EMAIL_RE.search(line) or URL_RE.search(line):
        return True
    if NOISE_KEYWORD_RE.search(line):
        return True
    if _is_phone_line(line):
        return True
    if DATE_RE.search(line) and not PHARMA_CUE_RE.search(line):
        return True
    if PIN_CODE_RE.search(line) and not PHARMA_CUE_RE.search(line):
        return True
    if re.match(r"^(?:s\.?no|sr\.?\s*no|rx)\b", line, re.IGNORECASE):
        return True
    # Letterheads in ALL CAPS with no pharma cues or DB match.
    if re.match(r"^(?:city|apollo|fortis|max|manipal|narayana|care|apex|govt|government)\b", line, re.IGNORECASE) and not PHARMA_CUE_RE.search(line):
        return True
    return False


def _extract_quantity(line: str) -> int:
    freq = FREQ_RE.search(line)
    if freq:
        per_day = sum(int(group) for group in freq.groups())
        days = DAYS_RE.search(line)
        if days:
            total = per_day * int(days.group(1))
        else:
            total = per_day
        return max(total, 1)

    for pattern in (QTY_LABEL_NUM_RE, QTY_WORD_NUM_RE):
        found = pattern.search(line)
        if found:
            try:
                value = int(found.group(1))
                if 0 < value <= 10000:
                    return value
            except (ValueError, IndexError):
                continue

    freq_code = FREQ_CODE_RE.search(line)
    days = DAYS_RE.search(line)
    if freq_code and days:
        mult = FREQ_MULTIPLIERS.get(freq_code.group(1).upper())
        if mult:
            return max(1, min(10000, mult * int(days.group(1))))

    found_x = QTY_X_NUM_RE.search(line)
    if found_x:
        try:
            value = int(found_x.group(1))
            if 0 < value <= 10000:
                return value
        except (ValueError, IndexError):
            pass
    return 1


def _clean_name(line: str) -> str:
    value = NUMBERING_RE.sub("", line)
    value = FORM_PREFIX_RE.sub("", value)
    value = FREQ_RE.sub(" ", value)
    value = FREQ_CODE_RE.sub(" ", value)
    value = DAYS_RE.sub(" ", value)
    value = QTY_LABEL_RE.sub(" ", value)
    value = QTY_WORD_RE.sub(" ", value)
    value = QTY_X_RE.sub(" ", value)
    value = TIMING_PHRASE_RE.sub(" ", value)
    value = re.sub(r"\(\s*\)", " ", value)
    value = re.sub(r"\s+", " ", value)
    value = value.strip(" -\u2013\u2014.:,;/\t")
    return value[:120]


def parse_prescription_text(raw_text: str) -> list[dict]:
    """Parse OCR/pasted text into ``{medicine_name, strength, quantity}`` rows."""
    items: list[dict] = []
    seen: set[str] = set()

    for raw_line in (raw_text or "").splitlines():
        line = raw_line.strip()
        if len(line) < 3 or not re.search(r"[A-Za-z]", line):
            continue
        if _is_noise_line(line):
            continue

        has_cues = bool(PHARMA_CUE_RE.search(line))
        has_db_match = _matches_known_db_item(line)
        if not has_cues and not has_db_match:
            continue

        name = _clean_name(line)
        if len(name) < 2 or not re.search(r"[A-Za-z]", name):
            continue

        strengths = STRENGTH_RE.findall(line)
        strength = " + ".join(dict.fromkeys(s.strip() for s in strengths))
        quantity = _extract_quantity(line)

        key = name.lower()
        if key in seen:
            continue
        seen.add(key)

        items.append(
            {
                "medicine_name": name,
                "strength": strength,
                "quantity": quantity,
            }
        )

    return items
