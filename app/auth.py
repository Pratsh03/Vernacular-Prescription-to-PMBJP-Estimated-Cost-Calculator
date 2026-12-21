"""Authentication (Email/Password, Phone OTP, Google OAuth 2.0) and saved prescriptions."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from pathlib import Path

from app.database import get_conn

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIREBASE_CONFIG_FILE = PROJECT_ROOT / "firebase-config.json"

SESSION_COOKIE = "ja_session"
SESSION_DAYS = 30
OTP_TTL_SECONDS = 300

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?\d{10,13}$")

# In-memory OTP store: {normalized_phone: {"code": "123456", "expires": epoch}}
_OTP_STORE: dict[str, dict] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(override=False)
    except Exception:
        pass


def firebase_config() -> dict:
    """Load Firebase Web config from firebase-config.json or environment variables."""
    _load_env()
    if FIREBASE_CONFIG_FILE.is_file():
        try:
            raw = json.loads(FIREBASE_CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("apiKey") and raw.get("projectId"):
                return {
                    "apiKey": str(raw.get("apiKey", "")).strip(),
                    "authDomain": str(raw.get("authDomain", "")).strip(),
                    "projectId": str(raw.get("projectId", "")).strip(),
                    "appId": str(raw.get("appId", "")).strip(),
                }
        except Exception:
            pass
    api_key = os.environ.get("FIREBASE_API_KEY", "").strip()
    project_id = os.environ.get("FIREBASE_PROJECT_ID", "").strip()
    if api_key and project_id:
        return {
            "apiKey": api_key,
            "authDomain": os.environ.get("FIREBASE_AUTH_DOMAIN", f"{project_id}.firebaseapp.com").strip(),
            "projectId": project_id,
            "appId": os.environ.get("FIREBASE_APP_ID", "").strip(),
        }
    return {}


def verify_firebase_id_token(id_token: str) -> tuple[dict, str]:
    """Verify a Firebase ID token via Firebase Identity Toolkit and upsert local user."""
    cfg = firebase_config()
    api_key = cfg.get("apiKey")
    if not api_key:
        raise ValueError("Firebase is not configured. Add firebase-config.json to the project folder.")
    token_str = (id_token or "").strip()
    if not token_str:
        raise ValueError("Missing Firebase ID token.")

    url = f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={urllib.parse.quote(api_key)}"
    req = urllib.request.Request(
        url,
        data=json.dumps({"idToken": token_str}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Could not verify Firebase token: {exc}") from exc

    users = payload.get("users") or []
    if not users:
        raise ValueError("Invalid or expired Firebase session.")
    fb = users[0]
    uid = str(fb.get("localId") or "").strip()
    if not uid:
        raise ValueError("Firebase user ID missing.")
    email = (fb.get("email") or "").strip().lower() or None
    phone = normalize_phone(fb.get("phoneNumber") or "") or None
    name = (fb.get("displayName") or "").strip()
    avatar = (fb.get("photoUrl") or "").strip()

    now = _now_iso()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE google_sub = ?", (f"fb:{uid}",)).fetchone()
        if not row and email:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row and phone:
            row = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        if row:
            conn.execute(
                """
                UPDATE users
                SET google_sub = COALESCE(NULLIF(google_sub, ''), ?),
                    email = COALESCE(email, ?),
                    phone = COALESCE(phone, ?),
                    name = COALESCE(NULLIF(?, ''), name),
                    avatar_url = COALESCE(NULLIF(?, ''), avatar_url),
                    last_login_at = ?
                WHERE id = ?
                """,
                (f"fb:{uid}", email, phone, name, avatar, now, row["id"]),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        else:
            fallback_name = name or (email.split("@")[0] if email else (f"User {phone[-4:]}" if phone else "User"))
            cur = conn.execute(
                """
                INSERT INTO users (name, email, phone, google_sub, avatar_url, created_at, last_login_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (fallback_name, email, phone, f"fb:{uid}", avatar, now, now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _public_user(row), create_session(row["id"])


def google_oauth_config() -> dict:
    _load_env()
    cid = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    csec = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    return {
        "configured": bool(cid and csec),
        "client_id": cid,
        "client_secret": csec,
    }


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if not stored or "$" not in stored:
        return False
    try:
        _, salt, expected_hex = stored.split("$", 2)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    if 10 <= len(digits) <= 13:
        return f"+{digits}"
    return ""


def _public_user(row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"] or row["email"] or row["phone"] or "User",
        "email": row["email"] or "",
        "phone": row["phone"] or "",
        "avatar_url": row["avatar_url"] or "",
        "has_google": bool(row["google_sub"]),
    }


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=SESSION_DAYS)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token, user_id, now.isoformat(), expires.isoformat()),
        )
        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now.isoformat(), user_id))
        conn.commit()
    return token


def get_user_by_session(token: str | None) -> dict | None:
    if not token:
        return None
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT u.*, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < _now_iso():
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
            return None
        return _public_user(row)


def delete_session(token: str | None) -> None:
    if not token:
        return
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()


def register_email_user(name: str, email: str, password: str, phone: str = "") -> tuple[dict, str]:
    clean_email = (email or "").strip().lower()
    if not EMAIL_RE.match(clean_email):
        raise ValueError("Please enter a valid email address.")
    if len(password or "") < 6:
        raise ValueError("Password must be at least 6 characters.")
    clean_phone = normalize_phone(phone) if phone.strip() else None
    if phone.strip() and not clean_phone:
        raise ValueError("Enter a valid 10-digit phone number.")

    now = _now_iso()
    pw_hash = hash_password(password)
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists. Please sign in.")
        if clean_phone:
            existing_p = conn.execute("SELECT id FROM users WHERE phone = ?", (clean_phone,)).fetchone()
            if existing_p:
                raise ValueError("This phone number is already registered.")
        cur = conn.execute(
            """
            INSERT INTO users (name, email, phone, password_hash, created_at, last_login_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ((name or "").strip() or clean_email.split("@")[0], clean_email, clean_phone, pw_hash, now, now),
        )
        user_id = cur.lastrowid
        conn.commit()
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _public_user(user_row), create_session(user_id)


def login_email_user(email: str, password: str) -> tuple[dict, str]:
    clean_email = (email or "").strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()
    if not row or not verify_password(password or "", row["password_hash"]):
        raise ValueError("Invalid email or password.")
    return _public_user(row), create_session(row["id"])


def send_phone_otp(phone: str) -> dict:
    clean_phone = normalize_phone(phone)
    if not clean_phone:
        raise ValueError("Enter a valid 10-digit Indian mobile number.")
    code = f"{secrets.randbelow(900000) + 100000}"
    _OTP_STORE[clean_phone] = {"code": code, "expires": time.time() + OTP_TTL_SECONDS}
    return {
        "phone": clean_phone,
        "expires_in": OTP_TTL_SECONDS,
        # Returned for local/API-free testing when no SMS gateway is configured.
        "demo_otp": code,
    }


def verify_phone_otp(phone: str, otp: str, name: str = "") -> tuple[dict, str]:
    clean_phone = normalize_phone(phone)
    if not clean_phone:
        raise ValueError("Invalid phone number.")
    entry = _OTP_STORE.get(clean_phone)
    if not entry or entry["expires"] < time.time():
        _OTP_STORE.pop(clean_phone, None)
        raise ValueError("OTP expired or not requested. Please request a new OTP.")
    if not hmac.compare_digest(entry["code"], (otp or "").strip()):
        raise ValueError("Incorrect OTP. Please try again.")
    _OTP_STORE.pop(clean_phone, None)

    now = _now_iso()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE phone = ?", (clean_phone,)).fetchone()
        if not row:
            cur = conn.execute(
                """
                INSERT INTO users (name, phone, created_at, last_login_at)
                VALUES (?, ?, ?, ?)
                """,
                ((name or "").strip() or f"User {clean_phone[-4:]}", clean_phone, now, now),
            )
            user_id = cur.lastrowid
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _public_user(row), create_session(row["id"])


def upsert_google_user(sub: str, email: str, name: str, avatar_url: str = "") -> tuple[dict, str]:
    now = _now_iso()
    clean_email = (email or "").strip().lower() or None
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE google_sub = ?", (sub,)).fetchone()
        if not row and clean_email:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()
        if row:
            conn.execute(
                """
                UPDATE users
                SET google_sub = ?, name = COALESCE(NULLIF(?, ''), name),
                    avatar_url = COALESCE(NULLIF(?, ''), avatar_url), last_login_at = ?
                WHERE id = ?
                """,
                (sub, name, avatar_url, now, row["id"]),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        else:
            cur = conn.execute(
                """
                INSERT INTO users (name, email, google_sub, avatar_url, created_at, last_login_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (name or "Google User", clean_email, sub, avatar_url, now, now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _public_user(row), create_session(row["id"])


def exchange_google_code(code: str, redirect_uri: str) -> tuple[dict, str]:
    cfg = google_oauth_config()
    if not cfg["configured"]:
        raise ValueError("Google login is not configured yet (set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET).")
    token_data = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=token_data, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        tokens = json.loads(resp.read().decode("utf-8"))
    access_token = tokens.get("access_token")
    if not access_token:
        raise ValueError("Google OAuth did not return an access token.")
    info_req = urllib.request.Request(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    with urllib.request.urlopen(info_req, timeout=10) as resp:
        info = json.loads(resp.read().decode("utf-8"))
    return upsert_google_user(
        sub=str(info["sub"]),
        email=str(info.get("email") or ""),
        name=str(info.get("name") or ""),
        avatar_url=str(info.get("picture") or ""),
    )


def save_user_prescription(user_id: int, title: str, items: list[dict], pmbjp_total: float, private_total: float | None) -> dict:
    now = _now_iso()
    clean_title = (title or "").strip()[:120] or f"Prescription ({len(items)} items)"
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_prescriptions (user_id, title, items_json, pmbjp_total, private_total, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, clean_title, json.dumps(items), float(pmbjp_total), private_total, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM saved_prescriptions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {
        "id": row["id"],
        "title": row["title"],
        "items": json.loads(row["items_json"]),
        "pmbjp_total": row["pmbjp_total"],
        "private_total": row["private_total"],
        "created_at": row["created_at"],
    }


def list_user_prescriptions(user_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM saved_prescriptions WHERE user_id = ? ORDER BY id DESC LIMIT 30",
            (user_id,),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "items": json.loads(r["items_json"]),
            "pmbjp_total": r["pmbjp_total"],
            "private_total": r["private_total"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_user_prescription(user_id: int, rx_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM saved_prescriptions WHERE id = ? AND user_id = ?",
            (rx_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
