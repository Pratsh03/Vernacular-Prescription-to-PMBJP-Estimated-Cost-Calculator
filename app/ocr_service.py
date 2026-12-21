"""In-memory local OCR with graceful fallback (100% API-free).

Privacy: the uploaded image bytes are processed in memory and discarded
immediately. Nothing is written to disk or to the database, and no request
body is logged.
"""

from __future__ import annotations

import io
import logging
import os
import shutil
from pathlib import Path

from app.prescription_parser import parse_prescription_text

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB

# Common Windows install locations for the UB-Mannheim Tesseract build.
WINDOWS_BINARY_CANDIDATES = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
)

IMAGE_MIME_BY_FORMAT = {
    "JPEG": "image/jpeg",
    "JPG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
    "GIF": "image/gif",
    "BMP": "image/bmp",
    "TIFF": "image/tiff",
}

class OCRUnavailable(RuntimeError):
    """Raised when neither Gemini Vision nor local Tesseract OCR is available."""


class OCRFailed(RuntimeError):
    """Raised when the image could not be read."""


def _load_env_file() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(PROJECT_ROOT / ".env", override=False)
    except Exception:
        pass


def _get_gemini_api_key() -> str:
    _load_env_file()
    return os.environ.get("GEMINI_API_KEY", "").strip()


def _gemini_sdk_available() -> bool:
    try:
        from google import genai  # noqa: F401
        from google.genai import types  # noqa: F401

        return True
    except Exception:
        return False


def _configure_binary() -> str:
    """Point pytesseract at an installed binary and return its path (may be '')."""
    binary = shutil.which("tesseract")
    if not binary:
        for candidate in WINDOWS_BINARY_CANDIDATES:
            if os.path.isfile(candidate):
                binary = candidate
                break

    if binary:
        try:
            import pytesseract

            pytesseract.pytesseract.tesseract_cmd = binary
        except Exception:  # pragma: no cover - depends on host
            pass
    return binary or ""


def _local_tesseract_status() -> dict:
    """Check local Tesseract binary and Python wrapper readiness."""
    try:
        import pytesseract  # noqa: F401
        from PIL import Image  # noqa: F401
    except Exception as exc:  # pragma: no cover - depends on host
        return {"available": False, "reason": f"Python OCR packages missing: {exc}"}

    binary = _configure_binary()

    try:
        import pytesseract

        version = str(pytesseract.get_tesseract_version())
    except Exception:
        version = ""

    if not version and not binary:
        return {
            "available": False,
            "reason": "Prescription photo scanning is not configured on this server. You can type or paste the medicines manually.",
        }
    return {
        "available": True,
        "provider": "local",
        "version": "ready",
    }


def tesseract_status() -> dict:
    """Report local photo-scanning readiness without raising."""
    return _local_tesseract_status()


def _detect_mime_type(data: bytes) -> str:
    """Validate uploaded bytes as a readable image in memory and return its MIME type."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as image:
            fmt = (image.format or "JPEG").upper()
            return IMAGE_MIME_BY_FORMAT.get(fmt, "image/jpeg")
    except Exception as exc:
        raise OCRFailed(
            "This file could not be read as an image. Try a JPG or PNG photo of a "
            "printed prescription, or type the medicines manually."
        ) from exc


def _extract_with_gemini(data: bytes, mime_type: str, api_key: str) -> dict:
    """Call Gemini Vision with structured JSON output and normalize into parser item shape."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=[
            types.Part.from_bytes(data=data, mime_type=mime_type),
            GEMINI_PROMPT,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=PrescriptionExtraction,
            temperature=0.0,
        ),
    )

    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, PrescriptionExtraction):
        raw_items = [item.model_dump() for item in parsed.items]
    elif isinstance(parsed, dict):
        raw_items = parsed.get("items") or []
    else:
        payload = json.loads(response.text or "{}")
        raw_items = payload.get("items") or []

    items: list[dict] = []
    raw_lines: list[str] = []
    for entry in raw_items:
        name = str(entry.get("name") or "").strip()[:120]
        if not name:
            continue
        strength = str(entry.get("strength") or "").strip()[:80]
        try:
            qty = max(1, min(10000, int(entry.get("quantity") or 1)))
        except (TypeError, ValueError):
            qty = 1
        items.append({"medicine_name": name, "strength": strength, "quantity": qty})
        parts = [name]
        if strength and strength.lower() not in name.lower():
            parts.append(strength)
        if qty > 1:
            parts.append(f"x {qty}")
        raw_lines.append(" ".join(parts))

    return {
        "raw_text": "\n".join(raw_lines),
        "items": items,
        "provider": "gemini",
    }


def preprocess_image_for_ocr(data: bytes) -> bytes:
    """Enhance an uploaded prescription photo in memory (orient, contrast, upscale) for sharper OCR."""
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(data)) as image:
        image = ImageOps.exif_transpose(image).convert("L")
        image = ImageOps.autocontrast(image, cutoff=1)
        width, height = image.size
        if width < 1400:
            scale = 1400 / max(width, 1)
            image = image.resize((int(width * scale), int(height * scale)))
        out = io.BytesIO()
        image.save(out, format="PNG")
        return out.getvalue()


def extract_text_from_image(data: bytes) -> str:
    """OCR an image held in memory via local Tesseract and return the extracted text."""
    if not data:
        raise OCRFailed("The uploaded file was empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise OCRFailed("The image is larger than 8 MB. Please upload a smaller photo.")

    status = _local_tesseract_status()
    if not status["available"]:
        raise OCRUnavailable(status["reason"])

    try:
        from PIL import Image, ImageOps
        import pytesseract
    except Exception as exc:  # pragma: no cover
        raise OCRUnavailable(f"OCR libraries are unavailable: {exc}") from exc

    _configure_binary()

    try:
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image).convert("L")
            width, height = image.size
            if width < 1400:
                scale = 1400 / max(width, 1)
                image = image.resize((int(width * scale), int(height * scale)))
            text = pytesseract.image_to_string(image, lang="eng", config="--psm 6")
    except Exception as exc:
        raise OCRFailed(
            "This file could not be read as an image. Try a JPG or PNG photo of a "
            "printed prescription, or type the medicines manually."
        ) from exc

    return (text or "").strip()


def extract_prescription_from_image(data: bytes) -> dict:
    """Extract prescription items in memory via local Tesseract (100% API-free)."""
    if not data:
        raise OCRFailed("The uploaded file was empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise OCRFailed("The image is larger than 8 MB. Please upload a smaller photo.")

    _detect_mime_type(data)
    raw_text = extract_text_from_image(data)
    items = parse_prescription_text(raw_text)
    return {
        "raw_text": raw_text,
        "items": items,
        "provider": "tesseract",
    }
