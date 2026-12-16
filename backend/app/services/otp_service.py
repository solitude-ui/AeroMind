"""Email OTP verification with Supabase (REST) storage and local dev fallback.

Security model:
- OTP is 6 digits from `secrets`, valid for 5 minutes, hashed with SHA-256
  before storage. The raw code is never saved.
- Maximum 5 verify attempts and 5 resend requests per session.
- Resend is rate limited by a cooldown (default 30 seconds).
- On success the OTP hash is removed (invalidated) and verified=true is set.
- Booking creation checks verified=true for the same email + session and then
  consumes the record so it cannot be reused.
"""

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import requests

from app.services.email_service import send_otp_email

logger = logging.getLogger("aeromind.otp")

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
OTP_FILE = DATA_DIR / "email_verifications.json"
_LOCK = threading.Lock()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def otp_ttl_seconds() -> int:
    return int(os.getenv("OTP_TTL_SECONDS", "300"))


def otp_max_attempts() -> int:
    return int(os.getenv("OTP_MAX_ATTEMPTS", "5"))


def otp_max_resends() -> int:
    return int(os.getenv("OTP_MAX_RESENDS", "5"))


def otp_resend_cooldown() -> int:
    return int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "30"))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _hash_otp(otp: str) -> str:
    secret = os.getenv("OTP_HASH_SECRET", "aeromind-otp-dev-secret")
    return hmac.new(secret.encode("utf-8"), otp.encode("utf-8"), hashlib.sha256).hexdigest()


def _supabase_config() -> tuple[str, str, str]:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_KEY")
        or ""
    )
    table = os.getenv("SUPABASE_VERIFICATIONS_TABLE", "email_verifications")
    return url, key, table


def _sb_configured() -> bool:
    url, key, _ = _supabase_config()
    return bool(url and key)


def _sb_headers() -> dict:
    _, key, _ = _supabase_config()
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


# Set when Supabase cannot store OTP records (missing table grants, missing
# table, network error). OTP storage then uses the local JSON file so the
# booking flow keeps working. Run backend/supabase_schema.sql to fix Supabase.
_SUPABASE_UNAVAILABLE = False


def _mark_supabase_unavailable(reason: str) -> None:
    global _SUPABASE_UNAVAILABLE
    if not _SUPABASE_UNAVAILABLE:
        logger.warning(
            "Supabase OTP storage unavailable (%s). Using local file store "
            "backend/data/email_verifications.json. Run backend/supabase_schema.sql "
            "in the Supabase SQL editor to grant service_role access.",
            reason,
        )
    _SUPABASE_UNAVAILABLE = True


def _use_supabase() -> bool:
    return _sb_configured() and not _SUPABASE_UNAVAILABLE


# ---------- local storage fallback ----------

def _read_local() -> dict:
    try:
        if OTP_FILE.exists():
            data = json.loads(OTP_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception as exc:
        logger.warning("Could not read local OTP store: %s", exc)
    return {}


def _write_local(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OTP_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---------- CRUD ----------

def _get_local_record(session_id: str) -> Optional[dict]:
    with _LOCK:
        return _read_local().get(session_id)


def _get_record(session_id: str) -> Optional[dict]:
    if _use_supabase():
        url, _, table = _supabase_config()
        try:
            resp = requests.get(
                f"{url}/rest/v1/{table}",
                headers=_sb_headers(),
                params={"booking_session_id": f"eq.{session_id}", "limit": "1"},
                timeout=8,
            )
            if resp.status_code >= 400:
                _mark_supabase_unavailable(f"GET {resp.status_code}: {resp.text[:160]}")
                return _get_local_record(session_id)
            rows = resp.json()
            return rows[0] if isinstance(rows, list) and rows else None
        except Exception as exc:
            _mark_supabase_unavailable(f"GET error: {exc}")
            return _get_local_record(session_id)
    return _get_local_record(session_id)


def _insert_local(record: dict) -> None:
    with _LOCK:
        data = _read_local()
        data[record["booking_session_id"]] = record
        _write_local(data)


def _insert_record(record: dict) -> None:
    if _use_supabase():
        url, _, table = _supabase_config()
        try:
            resp = requests.post(
                f"{url}/rest/v1/{table}",
                headers={**_sb_headers(), "Prefer": "return=minimal"},
                json=record,
                timeout=8,
            )
            if resp.status_code < 400:
                return
            reason = f"POST {resp.status_code}: {resp.text[:160]}"
        except Exception as exc:
            reason = f"POST error: {exc}"
        _mark_supabase_unavailable(reason)
    _insert_local(record)


def _update_local(session_id: str, patch: dict) -> None:
    with _LOCK:
        data = _read_local()
        if session_id in data:
            data[session_id].update(patch)
            _write_local(data)


def _update_record(session_id: str, patch: dict) -> None:
    if _use_supabase():
        url, _, table = _supabase_config()
        try:
            resp = requests.patch(
                f"{url}/rest/v1/{table}",
                headers={**_sb_headers(), "Prefer": "return=minimal"},
                params={"booking_session_id": f"eq.{session_id}"},
                json=patch,
                timeout=8,
            )
            if resp.status_code < 400:
                return
            reason = f"PATCH {resp.status_code}: {resp.text[:160]}"
        except Exception as exc:
            reason = f"PATCH error: {exc}"
        _mark_supabase_unavailable(reason)
    _update_local(session_id, patch)


# ---------- public API ----------

class OtpError(Exception):
    def __init__(self, message: str, status_code: int = 400, retry_after: Optional[int] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def send_otp(email: str, session_id: Optional[str] = None, passenger_name: str = "traveler") -> dict:
    email = normalize_email(email)
    if not EMAIL_RE.match(email):
        raise OtpError("Please enter a valid email address.", 400)

    session_id = (session_id or "").strip() or uuid.uuid4().hex
    now = _now()
    existing = _get_record(session_id)
    resend_count = 0

    if existing:
        if normalize_email(existing.get("email", "")) != email:
            raise OtpError("Email does not match this booking session. Please start again.", 400)

        last_sent = _parse_iso(existing.get("last_sent_at"))
        if last_sent:
            elapsed = (now - last_sent).total_seconds()
            cooldown = otp_resend_cooldown()
            if elapsed < cooldown:
                wait = int(cooldown - elapsed) + 1
                raise OtpError(
                    f"Please wait {wait} seconds before requesting a new code.",
                    429,
                    retry_after=wait,
                )

        resend_count = int(existing.get("resend_count") or 0)
        if resend_count >= otp_max_resends():
            raise OtpError(
                "Maximum resend limit reached for this session. Please start a new booking.",
                429,
            )
        resend_count += 1

    otp = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = now + timedelta(seconds=otp_ttl_seconds())
    otp_hash = _hash_otp(otp)

    patch = {
        "email": email,
        "otp_hash": otp_hash,
        "expires_at": expires_at.isoformat(),
        "verified": False,
        "consumed": False,
        "attempts": 0,
        "resend_count": resend_count,
        "last_sent_at": now.isoformat(),
    }
    if existing:
        _update_record(session_id, patch)
    else:
        _insert_record(
            {
                "id": str(uuid.uuid4()),
                "booking_session_id": session_id,
                "created_at": now.isoformat(),
                **patch,
            }
        )

    try:
        result = send_otp_email(
            email,
            otp,
            expires_minutes=max(1, otp_ttl_seconds() // 60),
            greeting_name=passenger_name or "traveler",
        )
    except Exception:
        # The code was never delivered. Remove it and clear the resend cooldown
        # so the user can try again immediately.
        try:
            _update_record(session_id, {"otp_hash": None, "last_sent_at": None})
        except Exception as cleanup_exc:
            logger.warning("OTP cleanup after email failure failed: %s", cleanup_exc)
        raise
    if result.get("provider") == "console":
        logger.warning("OTP for %s (dev mode): %s", email, otp)

    return {
        "booking_session_id": session_id,
        "email": email,
        "expires_in_seconds": otp_ttl_seconds(),
        "resend_cooldown_seconds": otp_resend_cooldown(),
        "resend_count": resend_count,
        "resends_remaining": max(0, otp_max_resends() - resend_count),
        "dev_otp": result.get("dev_otp"),
        "message": f"We sent a 6-digit code to {email}. It expires in {max(1, otp_ttl_seconds() // 60)} minutes.",
    }


def verify_otp(email: str, otp: str, session_id: str) -> dict:
    email = normalize_email(email)
    otp = (otp or "").strip()
    session_id = (session_id or "").strip()
    if not session_id:
        raise OtpError("Booking session is missing. Please request a new code.", 400)
    if not re.fullmatch(r"\d{6}", otp):
        raise OtpError("Please enter the 6-digit code.", 400)

    record = _get_record(session_id)
    if not record or not record.get("otp_hash"):
        if record and record.get("verified"):
            raise OtpError("This email is already verified. Please continue your booking.", 400)
        raise OtpError("No verification code found for this session. Please request a new code.", 400)

    if normalize_email(record.get("email", "")) != email:
        raise OtpError("Email does not match this booking session.", 400)

    now = _now()
    expires_at = _parse_iso(record.get("expires_at"))
    attempts = int(record.get("attempts") or 0)
    max_attempts = otp_max_attempts()

    if attempts >= max_attempts:
        raise OtpError("Too many incorrect attempts. Please request a new code.", 429)

    if expires_at and now > expires_at:
        raise OtpError("This code has expired. Please request a new code.", 400)

    if not hmac.compare_digest(str(record.get("otp_hash")), _hash_otp(otp)):
        attempts += 1
        remaining = max(0, max_attempts - attempts)
        _update_record(session_id, {"attempts": attempts})
        if remaining == 0:
            raise OtpError("Too many incorrect attempts. Please request a new code.", 429)
        raise OtpError(
            f"Incorrect code. Please try again. {remaining} attempt{'s' if remaining != 1 else ''} left.",
            400,
        )

    # Success: mark verified and invalidate the OTP hash.
    _update_record(
        session_id,
        {
            "verified": True,
            "consumed": False,
            "otp_hash": None,
            "verified_at": now.isoformat(),
        },
    )
    return {"verified": True, "booking_session_id": session_id, "message": "Email verified successfully."}


def check_verified(email: str, session_id: Optional[str]) -> bool:
    """Return True only if this email + session has a valid unused verification."""
    if not session_id:
        return False
    record = _get_record(session_id)
    if not record:
        return False
    return (
        bool(record.get("verified"))
        and not bool(record.get("consumed"))
        and normalize_email(record.get("email", "")) == normalize_email(email)
    )


def consume_verification(email: str, session_id: Optional[str]) -> None:
    """Invalidate a verified record after the booking is saved (single use)."""
    if not session_id:
        return
    if not check_verified(email, session_id):
        return
    _update_record(session_id, {"verified": False, "consumed": True})
