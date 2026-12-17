"""Reusable email service for OTP verification and booking confirmation.

Provider order:
1. Resend HTTP API (set RESEND_API_KEY and EMAIL_FROM).
2. Gmail / SMTP via smtplib (set SMTP_USER and SMTP_PASSWORD; Gmail SMTP host
   is used by default, override with SMTP_HOST / SMTP_PORT).
3. Development mode: no provider configured. The email is logged to the
   server console, and OTP emails return the code to the caller so the flow
   can be tested locally. Never enable this in production.
"""

import base64
import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Optional

import requests

logger = logging.getLogger("aeromind.email")

RESEND_API_URL = "https://api.resend.com/emails"

BRAND_TEAL = "#0F6B5D"
BRAND_LIGHT = "#E6F2F0"
BRAND_BG = "#F8FAFC"
BRAND_BORDER = "#E2E8F0"
TEXT_DARK = "#0F172A"
TEXT_MUTED = "#64748B"


class EmailSendError(Exception):
    """Raised when the configured email provider fails to send."""


def provider_configured() -> bool:
    return bool(os.getenv("RESEND_API_KEY") or _smtp_configured())


def _smtp_configured() -> bool:
    return bool(os.getenv("SMTP_USER") and os.getenv("SMTP_PASSWORD"))


def _email_shell(title: str, body_html: str, footer_note: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{title}</title>
  </head>
  <body style="margin:0;padding:0;background:{BRAND_BG};font-family:Arial,Helvetica,sans-serif;color:{TEXT_DARK};">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BRAND_BG};padding:24px 12px;">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border:1px solid {BRAND_BORDER};border-radius:16px;overflow:hidden;">
            <tr>
              <td style="background:{BRAND_TEAL};padding:20px 28px;color:#ffffff;font-size:18px;font-weight:bold;letter-spacing:0.3px;">
                AeroMind Flight Booking
              </td>
            </tr>
            <tr>
              <td style="padding:28px;">
                {body_html}
              </td>
            </tr>
            <tr>
              <td style="padding:16px 28px;background:{BRAND_BG};border-top:1px solid {BRAND_BORDER};color:{TEXT_MUTED};font-size:12px;line-height:18px;">
                {footer_note or "This email was sent automatically by AeroMind. Please do not reply."}
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""


def build_otp_email_html(otp: str, expires_minutes: int, greeting_name: str = "traveler") -> str:
    body = f"""
      <p style="margin:0 0 14px;font-size:15px;line-height:22px;">Hello {greeting_name},</p>
      <p style="margin:0 0 18px;font-size:15px;line-height:22px;">
        Thank you for your flight booking request. Use the verification code below to confirm your email address.
      </p>
      <div style="margin:0 0 20px;padding:18px;text-align:center;background:{BRAND_LIGHT};border-radius:12px;">
        <div style="font-size:12px;letter-spacing:1.5px;text-transform:uppercase;color:{BRAND_TEAL};margin-bottom:6px;">Your verification code</div>
        <div style="font-size:34px;font-weight:bold;letter-spacing:8px;color:{BRAND_TEAL};">{otp}</div>
      </div>
      <p style="margin:0 0 14px;font-size:14px;line-height:21px;color:{TEXT_DARK};">
        This code expires in <strong>{expires_minutes} minutes</strong>. If it expires, you can request a new code.
      </p>
      <p style="margin:0;padding:12px 14px;background:{BRAND_BG};border-radius:10px;font-size:13px;line-height:20px;color:{TEXT_MUTED};">
        <strong style="color:{TEXT_DARK};">Security notice:</strong> Never share this code with anyone. AeroMind staff will never ask you for your code. If you did not request this booking, you can ignore this email.
      </p>
    """
    return _email_shell("Flight Booking - Email Verification", body)


def build_confirmation_email_html(
    passenger_name: str,
    booking_reference: str,
    flight: dict,
    passengers_count: int,
    total_price,
    currency: str = "USD",
) -> str:
    airline = flight.get("airlineName", "Airline")
    flight_no = flight.get("flightNumber", "")
    origin = flight.get("departureIata", "")
    dest = flight.get("arrivalIata", "")
    origin_city = flight.get("departureCity", "")
    dest_city = flight.get("arrivalCity", "")
    date = flight.get("date", "")
    dep_time = flight.get("departureTime", "")
    arr_time = flight.get("arrivalTime", "")
    cabin = flight.get("cabin", "")

    def row(label: str, value: str) -> str:
        return (
            f'<tr><td style="padding:8px 0;color:{TEXT_MUTED};font-size:13px;width:42%;">{label}</td>'
            f'<td style="padding:8px 0;color:{TEXT_DARK};font-size:13px;font-weight:bold;text-align:right;">{value}</td></tr>'
        )

    body = f"""
      <p style="margin:0 0 14px;font-size:15px;line-height:22px;">Hello {passenger_name},</p>
      <p style="margin:0 0 18px;font-size:15px;line-height:22px;">
        Your flight is confirmed. Your booking reference is:
      </p>
      <div style="margin:0 0 20px;padding:14px;text-align:center;background:{BRAND_LIGHT};border-radius:12px;">
        <span style="font-size:22px;font-weight:bold;letter-spacing:3px;color:{BRAND_TEAL};">{booking_reference}</span>
      </div>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid {BRAND_BORDER};border-bottom:1px solid {BRAND_BORDER};margin-bottom:18px;">
        {row("Flight", f"{airline} · {flight_no}")}
        {row("Route", f"{origin} ({origin_city}) to {dest} ({dest_city})")}
        {row("Date", str(date))}
        {row("Departure", str(dep_time))}
        {row("Arrival (local time)", str(arr_time))}
        {row("Cabin", str(cabin))}
        {row("Passengers", str(passengers_count))}
        {row("Total paid", f"{currency} {total_price}")}
      </table>
      <p style="margin:0 0 14px;font-size:14px;line-height:21px;">
        Your PDF flight ticket is attached to this email. Please keep it and show it at the airport.
      </p>
      <p style="margin:0;font-size:13px;line-height:20px;color:{TEXT_MUTED};">
        If you did not make this booking, contact AeroMind support immediately.
      </p>
    """
    return _email_shell("Your AeroMind Flight Ticket", body)


def _send_via_resend(
    to: str,
    subject: str,
    html: str,
    attachments: Optional[list[dict]] = None,
) -> str:
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("EMAIL_FROM", "AeroMind <onboarding@resend.dev>").strip()
    payload: dict = {"from": sender, "to": [to], "subject": subject, "html": html}
    if attachments:
        payload["attachments"] = attachments
    try:
        resp = requests.post(
            RESEND_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15,
        )
    except requests.RequestException as exc:
        raise EmailSendError(f"Resend request failed: {exc}") from exc
    if resp.status_code >= 400:
        raise EmailSendError(f"Resend error {resp.status_code}: {resp.text[:300]}")
    return "resend"


def _send_via_smtp(
    to: str,
    subject: str,
    html: str,
    attachments: Optional[list[dict]] = None,
) -> str:
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    port = int(os.getenv("SMTP_PORT", "587"))
    sender = os.getenv("EMAIL_FROM", user).strip()

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content("Please view this email in an HTML-capable mail client.")
    msg.add_alternative(html, subtype="html")
    for att in attachments or []:
        try:
            data = base64.b64decode(att["content"])
        except Exception:
            continue
        msg.add_attachment(
            data,
            maintype="application",
            subtype="pdf",
            filename=att.get("filename", "ticket.pdf"),
        )

    try:
        with smtplib.SMTP(host, port, timeout=20) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
    except Exception as exc:
        raise EmailSendError(f"SMTP send failed: {exc}") from exc
    return "smtp"


def send_email(
    to: str,
    subject: str,
    html: str,
    attachments: Optional[list[dict]] = None,
) -> str:
    """Send an HTML email. attachments: [{"filename": str, "content": base64 str}].

    Returns the provider name that handled the email. Raises EmailSendError if
    a configured provider fails. When no provider is configured, logs the
    email and returns "console" (development mode).
    """
    to = (to or "").strip()
    if not to or "@" not in to:
        raise EmailSendError("Invalid recipient email address.")

    if os.getenv("RESEND_API_KEY", "").strip():
        return _send_via_resend(to, subject, html, attachments)
    if _smtp_configured():
        return _send_via_smtp(to, subject, html, attachments)

    logger.warning(
        "EMAIL DEV MODE: no provider configured. Would send '%s' to %s (attachments: %s)",
        subject,
        to,
        [a.get("filename") for a in attachments or []],
    )
    return "console"


def send_otp_email(to: str, otp: str, expires_minutes: int = 5, greeting_name: str = "traveler") -> dict:
    """Send the OTP email. Returns {"provider": str, "dev_otp": Optional[str]}."""
    html = build_otp_email_html(otp, expires_minutes, greeting_name)
    provider = send_email(to, "Flight Booking - Email Verification", html)
    dev_otp = otp if provider == "console" else None
    return {"provider": provider, "dev_otp": dev_otp}


def send_ticket_email(
    to: str,
    passenger_name: str,
    booking_reference: str,
    flight: dict,
    passengers_count: int,
    total_price,
    currency: str,
    pdf_bytes: bytes,
) -> str:
    html = build_confirmation_email_html(
        passenger_name, booking_reference, flight, passengers_count, total_price, currency
    )
    attachment = {
        "filename": f"AeroMind-Ticket-{booking_reference}.pdf",
        "content": base64.b64encode(pdf_bytes).decode("ascii"),
    }
    return send_email(
        to,
        f"Booking Confirmed {booking_reference} - Your AeroMind Flight Ticket",
        html,
        attachments=[attachment],
    )
