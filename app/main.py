"""FastAPI application for the PMBJP estimated-cost transparency MVP.

Run with:  python -m uvicorn app.main:app --reload
Pages:     /          calculator
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import urllib.parse

from fastapi import Cookie, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import __version__
from app.auth import (
    SESSION_COOKIE,
    create_session,
    delete_session,
    delete_user_prescription,
    exchange_google_code,
    firebase_config,
    get_user_by_session,
    google_oauth_config,
    list_user_prescriptions,
    login_email_user,
    register_email_user,
    save_user_prescription,
    send_phone_otp,
    verify_firebase_id_token,
    verify_phone_otp,
)
from app.database import active_catalog_version, fetch_catalog, fetch_synonyms, init_db
from app.evaluation import export_csv, log_evaluation, savings_metrics, update_evaluation
from app.i18n import DISCLAIMERS, LANGUAGES, STORE_FINDER_LABELS, build_readouts
from app.matching import calculate, find_substitutes, normalize, preview, suggest
from app.ocr_service import (
    MAX_UPLOAD_BYTES,
    OCRFailed,
    OCRUnavailable,
    extract_prescription_from_image,
    preprocess_image_for_ocr,
    tesseract_status,
)
from app.prescription_parser import parse_prescription_text
from app.store_finder import find_nearby_stores, geocode_india
from app.tts_service import SUPPORTED_LANGS, TTSUnavailable, synthesize_mp3, tts_status

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Prescription-to-PMBJP Estimated Cost Calculator",
    description=(
        "Educational, deterministic cost estimation against the PMBJP generic "
        "medicine catalogue. Not medical advice."
    ),
    version=__version__,
    lifespan=lifespan,
)


# --------------------------------------------------------------------------
# Request models
# --------------------------------------------------------------------------
class ItemIn(BaseModel):
    name: str = Field(default="", max_length=200)
    strength: str = Field(default="", max_length=80)
    quantity: int = Field(default=1, ge=1, le=10000)
    # Set only when the human explicitly accepted a suggestion in Step 2.
    confirmed_code: str = Field(default="", max_length=32)


class CalculateIn(BaseModel):
    items: list[ItemIn] = Field(default_factory=list, max_length=60)
    private_mrp_total: float | None = Field(default=None, ge=0, le=100_000_000)
    language_used: str = Field(default="en", max_length=5)
    record: bool = True


class PreviewIn(BaseModel):
    items: list[ItemIn] = Field(default_factory=list, max_length=60)


class TextIn(BaseModel):
    text: str = Field(default="", max_length=20000)


class TTSIn(BaseModel):
    text: str = Field(default="", max_length=3000)
    lang: str = Field(default="en", max_length=5)
    voice_gender: str = Field(default="female", max_length=10)


class EvaluationUpdateIn(BaseModel):
    private_mrp_total: float | None = Field(default=None, ge=0, le=100_000_000)
    language_used: str | None = Field(default=None, max_length=5)


class RegisterIn(BaseModel):
    name: str = Field(default="", max_length=100)
    email: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=20)


class LoginEmailIn(BaseModel):
    email: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=200)


class PhoneOtpSendIn(BaseModel):
    phone: str = Field(default="", max_length=20)


class PhoneOtpVerifyIn(BaseModel):
    phone: str = Field(default="", max_length=20)
    otp: str = Field(default="", max_length=10)
    name: str = Field(default="", max_length=100)


class SavePrescriptionIn(BaseModel):
    title: str = Field(default="", max_length=120)
    items: list[ItemIn] = Field(default_factory=list, max_length=60)
    pmbjp_total: float = Field(default=0, ge=0)
    private_total: float | None = Field(default=None, ge=0)


class FirebaseTokenIn(BaseModel):
    id_token: str = Field(default="", max_length=8000)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _language(value: str | None) -> str:
    return value if value in SUPPORTED_LANGS else "en"


def _catalog_payload() -> list[dict]:
    rows = fetch_catalog(active_catalog_version())
    aliases: dict[str, list[str]] = {}
    for syn in fetch_synonyms():
        aliases.setdefault(syn["drug_code"], []).append(syn["brand_name"])
    for row in rows:
        row["aliases"] = sorted(aliases.get(row["drug_code"], []))
    return rows


def _extract_response(raw_text: str, source: str) -> dict:
    items = parse_prescription_text(raw_text)
    return {
        "source": source,
        "raw_text": raw_text,
        "items": items,
        "count": len(items),
        "notice": (
            "Check every row below before calculating. Quantities are read from the "
            "prescription text and may be wrong; the prescription image itself is "
            "discarded immediately and is never stored."
        ),
    }


# --------------------------------------------------------------------------
# Pages and static assets
# --------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    ocr = tesseract_status()
    return {
        "status": "ok",
        "version": __version__,
        "catalog_version": active_catalog_version(),
        "ocr": ocr,
        "tts": tts_status(),
        "languages": LANGUAGES,
    }


@app.get("/api/catalog")
def catalog(q: str = "", limit: int = 60) -> dict:
    """Catalogue rows plus brand aliases, for autocomplete suggestions (typo-tolerant)."""
    limit = max(1, min(limit, 200))
    all_rows = _catalog_payload()
    rows = all_rows
    needle = normalize(q)
    if needle:
        exact_rows = [
            row
            for row in all_rows
            if needle in normalize(row["generic_name"])
            or needle in normalize(row["drug_code"])
            or any(needle in normalize(alias) for alias in row["aliases"])
        ]
        if len(exact_rows) < min(5, limit) and len(needle) >= 3:
            seen_codes = {r["drug_code"] for r in exact_rows}
            by_code = {r["drug_code"]: r for r in all_rows}
            fuzzy_hits = suggest(q, "", all_rows, fetch_synonyms(), limit=limit)
            for hit in fuzzy_hits:
                code = hit["drug_code"]
                if code not in seen_codes and code in by_code:
                    exact_rows.append(by_code[code])
                    seen_codes.add(code)
        rows = exact_rows
    return {
        "count": len(rows),
        "total": len(all_rows),
        "catalog_version": active_catalog_version(),
        "items": rows[:limit],
    }


@app.get("/api/substitutes")
def substitutes(name: str = "", drug_code: str = "", limit: int = 8) -> dict:
    """Return PMBJP generic substitutes sharing the same active salt."""
    limit = max(1, min(limit, 20))
    rows = find_substitutes(name, drug_code, _catalog_payload(), fetch_synonyms(), limit=limit)
    return {"items": rows, "count": len(rows)}


@app.post("/api/preview")
def preview_items(payload: PreviewIn) -> dict:
    """Step 2 live check: exact match status plus fuzzy suggestions with confidence.

    Read-only. Nothing is priced and nothing is logged.
    """
    # Keep empty rows so each result index still matches its table row.
    rows = [item.model_dump() for item in payload.items]
    catalog_rows = _catalog_payload()
    results = preview(rows, catalog_rows, fetch_synonyms())
    return {
        "rows": results,
        "catalog_version": active_catalog_version(),
        "notice": (
            "Suggestions are similarity hints only. A row is priced only after you "
            "confirm the exact PMBJP product."
        ),
    }


@app.post("/api/ocr-preprocess")
async def ocr_preprocess(file: UploadFile = File(...)) -> Response:
    """Enhance an uploaded prescription image in memory for sharper local OCR."""
    data = await file.read()
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Invalid image size.")
    try:
        png_bytes = preprocess_image_for_ocr(data)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read image: {exc}") from exc
    finally:
        del data
    return Response(content=png_bytes, media_type="image/png", headers={"Cache-Control": "no-store"})


@app.post("/api/extract")
async def extract(file: UploadFile = File(...)) -> dict:
    """OCR an uploaded prescription/bill image. Processed in memory only."""
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image is larger than 8 MB.")
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    try:
        extracted = extract_prescription_from_image(data)
    except OCRUnavailable as exc:
        return JSONResponse(
            status_code=503,
            content={
                "detail": str(exc),
                "ocr_available": False,
                "hint": "You can type the medicines manually in the input panel.",
            },
        )
    except OCRFailed as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        # Explicitly release the image bytes; nothing is persisted.
        del data

    raw_text = extracted.get("raw_text", "")
    items = extracted.get("items") or []
    if not raw_text and not items:
        raise HTTPException(
            status_code=422,
            detail="No readable text was found in this image. Try a clearer photo or type the medicines.",
        )
    return {
        "source": file.filename or "upload",
        "raw_text": raw_text,
        "items": items,
        "count": len(items),
        "notice": (
            "Check every row below before calculating. Quantities are read from the "
            "prescription text and may be wrong; the prescription image itself is "
            "discarded immediately and is never stored."
        ),
    }


@app.post("/api/extract-text")
def extract_text(payload: TextIn) -> dict:
    """Parse pasted prescription text with the same conservative parser."""
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Please paste some prescription text first.")
    return _extract_response(payload.text, source="pasted_text")


@app.post("/api/calculate")
def calculate_estimate(payload: CalculateIn) -> dict:
    """Deterministic pricing on human-confirmed rows, plus an anonymised log row."""
    rows = [item.model_dump() for item in payload.items if item.name.strip()]
    if not rows:
        raise HTTPException(
            status_code=400,
            detail="Add at least one medicine name, then confirm the list.",
        )

    catalog_rows = _catalog_payload()
    result = calculate(rows, catalog_rows, fetch_synonyms())
    lang = _language(payload.language_used)

    estimated_private_total = result.get("estimated_private_total")
    if payload.private_mrp_total is not None:
        effective_private = payload.private_mrp_total
        is_estimated_private_mrp = False
    elif estimated_private_total is not None and estimated_private_total > 0:
        effective_private = estimated_private_total
        is_estimated_private_mrp = True
    else:
        effective_private = None
        is_estimated_private_mrp = False

    metrics = savings_metrics(result["total"], effective_private)
    metrics["is_estimated_private_mrp"] = is_estimated_private_mrp

    evaluation_id = None
    if payload.record:
        evaluation_id = log_evaluation(
            total_items=len(rows),
            matched_items=result["matched_count"],
            total=result["total"],
            private_total=payload.private_mrp_total,
            lang=lang,
        )

    return {
        **result,
        "total_items": len(rows),
        "match_rate_pct": round((result["matched_count"] / len(rows)) * 100, 2),
        "catalog_version": active_catalog_version(),
        "language_options": LANGUAGES,
        "store_finder_labels": STORE_FINDER_LABELS,
        "disclaimers": DISCLAIMERS,
        "readouts": build_readouts(result, metrics),
        "evaluation_id": evaluation_id,
        "is_estimated_private_mrp": is_estimated_private_mrp,
        "savings": metrics,
        "notice": (
            "Prices are indicative PMBJP MRPs for the catalogue version shown. "
            "Unmatched items are excluded from the total so it is never distorted."
        ),
    }


@app.post("/api/tts")
async def text_to_speech(payload: TTSIn) -> Response:
    """Return an MP3 of the vernacular summary (edge-tts neural voices)."""
    if payload.lang not in SUPPORTED_LANGS:
        raise HTTPException(status_code=400, detail="Language must be en, hi or kn.")
    try:
        audio = await synthesize_mp3(payload.text, payload.lang, payload.voice_gender)
    except TTSUnavailable as exc:
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc), "fallback": "browser_speech_synthesis"},
        )
    return Response(
        content=audio,
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'inline; filename="pmbjp-summary.mp3"',
        },
    )


@app.get("/api/stores/nearby")
def nearby_stores(lat: float, lon: float, radius: int = 8000) -> dict:
    """Return nearby Jan Aushadhi Kendras and affordable pharmacies around lat/lon."""
    return find_nearby_stores(lat=lat, lon=lon, radius_m=radius)


@app.get("/api/stores/search")
def search_stores(q: str = "", radius: int = 8000) -> dict:
    """Geocode an Indian city, area, or PIN code and return nearby stores."""
    if not q.strip():
        raise HTTPException(status_code=400, detail="Enter a city, area, or PIN code to search.")
    loc = geocode_india(q)
    if not loc:
        encoded = q.strip().replace(" ", "+")
        return {
            "lat": None,
            "lon": None,
            "query": q.strip(),
            "stores": [],
            "fallback": True,
            "reason": f"Could not locate “{q.strip()}”. Try a major city or 6-digit PIN code.",
            "google_maps_url": f"https://www.google.com/maps/search/Jan+Aushadhi+Kendra+near+{encoded}",
        }
    result = find_nearby_stores(lat=loc["lat"], lon=loc["lon"], radius_m=radius)
    result["location_label"] = loc["display_name"]
    return result


# --------------------------------------------------------------------------
# Field study (anonymised) API
# --------------------------------------------------------------------------
@app.patch("/api/evaluation/{evaluation_id}")
def patch_evaluation(evaluation_id: int, payload: EvaluationUpdateIn) -> dict:
    """Attach a household's private bill, or record the language actually used."""
    if payload.private_mrp_total is None and payload.language_used is None:
        raise HTTPException(status_code=400, detail="Nothing to update.")
    updated = update_evaluation(
        evaluation_id,
        private_total=payload.private_mrp_total,
        lang=_language(payload.language_used) if payload.language_used else None,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="That field-study entry does not exist.")
    if updated.get("savings"):
        updated["savings"]["is_estimated_private_mrp"] = False
    return {"entry": updated, "savings": updated["savings"]}


@app.get("/api/evaluations/export.csv", include_in_schema=False)
def download_evaluations() -> Response:
    csv_text = export_csv()
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="pmbjp_field_study.csv"',
            "Cache-Control": "no-store",
        },
    )


# --------------------------------------------------------------------------
# Authentication & Saved Prescriptions API
# --------------------------------------------------------------------------
def _set_session_cookie(resp: JSONResponse | RedirectResponse, token: str) -> None:
    resp.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=30 * 24 * 3600,
        path="/",
    )


@app.get("/api/auth/me")
def auth_me(ja_session: str | None = Cookie(default=None)) -> dict:
    user = get_user_by_session(ja_session)
    fb_cfg = firebase_config()
    return {
        "user": user,
        "google_configured": google_oauth_config()["configured"],
        "firebase_config": fb_cfg if fb_cfg else None,
    }


@app.post("/api/auth/firebase")
def auth_firebase(payload: FirebaseTokenIn) -> JSONResponse:
    try:
        user, token = verify_firebase_id_token(payload.id_token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    resp = JSONResponse({"user": user})
    _set_session_cookie(resp, token)
    return resp


@app.post("/api/auth/register")
def auth_register(payload: RegisterIn) -> JSONResponse:
    try:
        user, token = register_email_user(payload.name, payload.email, payload.password, payload.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    resp = JSONResponse({"user": user})
    _set_session_cookie(resp, token)
    return resp


@app.post("/api/auth/login")
def auth_login(payload: LoginEmailIn) -> JSONResponse:
    try:
        user, token = login_email_user(payload.email, payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    resp = JSONResponse({"user": user})
    _set_session_cookie(resp, token)
    return resp


@app.post("/api/auth/phone/send-otp")
def auth_phone_send_otp(payload: PhoneOtpSendIn) -> dict:
    try:
        return send_phone_otp(payload.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/auth/phone/verify-otp")
def auth_phone_verify_otp(payload: PhoneOtpVerifyIn) -> JSONResponse:
    try:
        user, token = verify_phone_otp(payload.phone, payload.otp, payload.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    resp = JSONResponse({"user": user})
    _set_session_cookie(resp, token)
    return resp


@app.get("/api/auth/google/start")
def auth_google_start(request: Request) -> RedirectResponse:
    cfg = google_oauth_config()
    if not cfg["configured"]:
        return RedirectResponse(url="/?auth_error=google_not_configured")
    base = str(request.base_url).rstrip("/")
    redirect_uri = f"{base}/api/auth/google/callback"
    params = urllib.parse.urlencode(
        {
            "client_id": cfg["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "select_account",
        }
    )
    return RedirectResponse(url=f"https://accounts.google.com/o/oauth2/v2/auth?{params}")


@app.get("/api/auth/google/callback")
def auth_google_callback(request: Request, code: str = "") -> RedirectResponse:
    if not code:
        return RedirectResponse(url="/?auth_error=google_cancelled")
    base = str(request.base_url).rstrip("/")
    redirect_uri = f"{base}/api/auth/google/callback"
    try:
        _, token = exchange_google_code(code, redirect_uri)
    except Exception:
        return RedirectResponse(url="/?auth_error=google_failed")
    resp = RedirectResponse(url="/")
    _set_session_cookie(resp, token)
    return resp


@app.post("/api/auth/logout")
def auth_logout(ja_session: str | None = Cookie(default=None)) -> JSONResponse:
    delete_session(ja_session)
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


@app.get("/api/prescriptions")
def get_prescriptions(ja_session: str | None = Cookie(default=None)) -> dict:
    user = get_user_by_session(ja_session)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to view saved prescriptions.")
    return {"items": list_user_prescriptions(user["id"])}


@app.post("/api/prescriptions")
def create_prescription(payload: SavePrescriptionIn, ja_session: str | None = Cookie(default=None)) -> dict:
    user = get_user_by_session(ja_session)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to save prescriptions.")
    items = [i.model_dump() for i in payload.items]
    saved = save_user_prescription(user["id"], payload.title, items, payload.pmbjp_total, payload.private_total)
    return {"item": saved}


@app.delete("/api/prescriptions/{rx_id}")
def remove_prescription(rx_id: int, ja_session: str | None = Cookie(default=None)) -> dict:
    user = get_user_by_session(ja_session)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in first.")
    ok = delete_user_prescription(user["id"], rx_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Saved prescription not found.")
    return {"ok": True}
