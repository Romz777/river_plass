"""
alert_engine.py

Alert Engine Module for Early-Warning Response System.

Sends email alerts to NGOs when high-risk plastic leakage events are detected.
Uses SMTP for email delivery. Requires environment variables:
- ALERT_EMAIL: Email address to send from
- ALERT_PASSWORD: Email password or app-specific password
"""

import os
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Dict, Optional
from datetime import datetime

from ngo_loader import get_ngos_by_states
from basin_mapping import get_states_for_river
from risk_engine import get_risk_level


# SMTP Configuration (Gmail example - adjust for your email provider)
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))


def _normalize_phone(phone: str, default_country: str = "+91") -> str:
    """
    Best-effort phone normalization for SMS gateways (India default +91).
    Returns an E.164-ish string when possible, otherwise original-ish cleaned digits.
    """
    if phone is None:
        return ""

    raw = str(phone).strip()
    # Keep leading + if present, then remove other non-digits
    cleaned = raw.replace(" ", "")
    if cleaned.startswith("+"):
        digits = "+" + "".join(ch for ch in cleaned[1:] if ch.isdigit())
        return digits

    digits_only = "".join(ch for ch in cleaned if ch.isdigit())
    if not digits_only:
        return ""

    # Common cases for Indian numbers
    if len(digits_only) == 10:
        return f"{default_country}{digits_only}"
    if len(digits_only) == 12 and digits_only.startswith("91"):
        return f"+{digits_only}"

    # Fallback: return cleaned digits with +
    return f"+{digits_only}"


def send_sms_alert(
    ngo_phone: str,
    river: str,
    predicted_kg_day: float,
    risk_score: float,
    twilio_account_sid: Optional[str] = None,
    twilio_auth_token: Optional[str] = None,
    twilio_from_number: Optional[str] = None,
) -> bool:
    """
    Send SMS via a free/simple provider.

    Default: Textbelt (free test key "textbelt" with a small daily quota).
    Set/override via environment variables:
    - SMS_PROVIDER=textbelt
    - TEXTBELT_API_KEY=textbelt  (or your key)

    If provider isn't configured, SMS sending is skipped (returns False).
    """
    provider = os.getenv("SMS_PROVIDER", "textbelt").strip().lower()
    if provider != "textbelt":
        # Keep SMS optional and provider-specific.
        return False

    api_key = os.getenv("TEXTBELT_API_KEY", "textbelt")
    if not api_key:
        return False

    phone = _normalize_phone(ngo_phone)
    if not phone:
        return False

    risk_level = get_risk_level(risk_score)
    # Keep message short enough for typical SMS length constraints.
    body = (
        f"Plastic alert: {river}. "
        f"{predicted_kg_day:,.0f} kg/day. "
        f"Risk {risk_score:.2f} ({risk_level})."
    )

    sms_url = os.getenv("TEXTBELT_SMS_URL", "https://textbelt.com/text")

    try:
        resp = requests.post(
            sms_url,
            data={
                "phone": phone,
                "message": body,
                "key": api_key,
            },
            timeout=30,
        )
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("success") is True:
            return True

        print(f"SMS failed for {phone}: {payload}")
        return False
    except Exception as e:
        print(f"Error sending SMS to {phone}: {str(e)}")
        return False


def send_email_alert(
    ngo_email: str,
    river: str,
    predicted_kg_day: float,
    risk_score: float,
    alert_email: Optional[str] = None,
    alert_password: Optional[str] = None
) -> bool:
    """
    Send email alert to a single NGO.

    Args:
        ngo_email: Recipient email address
        river: River name where high-risk event detected
        predicted_kg_day: Predicted plastic leakage in kg/day
        risk_score: Computed risk score
        alert_email: Sender email (from env var ALERT_EMAIL if not provided)
        alert_password: Sender password (from env var ALERT_PASSWORD if not provided)

    Returns:
        True if email sent successfully, False otherwise
    """
    # Get credentials from environment if not provided
    if alert_email is None:
        alert_email = os.getenv("ALERT_EMAIL")
    if alert_password is None:
        alert_password = os.getenv("ALERT_PASSWORD")

    if not alert_email or not alert_password:
        print(
            "Warning: ALERT_EMAIL and ALERT_PASSWORD environment variables not set. "
            "Skipping email alert."
        )
        return False

    # Get risk level
    risk_level = get_risk_level(risk_score)

    # Create email message
    msg = MIMEMultipart()
    msg["From"] = alert_email
    msg["To"] = ngo_email
    msg["Subject"] = f"🚨 Plastic Leakage Alert – {river} Basin"

    # Email body
    body = f"""
Plastic Leakage Early-Warning Alert

River Basin: {river}
Predicted Leakage: {predicted_kg_day:,.2f} kg/day ({predicted_kg_day/1000:,.2f} tons/day)
Risk Score: {risk_score:.2f}
Risk Level: {risk_level}

Alert Time: {datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}

Suggested Action:
Deploy cleanup teams and interception barriers along the {river} basin.
Coordinate with local authorities and other environmental organizations.

This is an automated alert from the Plastic Leakage Early-Warning System.

---
For questions or to update your contact information, please contact the system administrator.
    """.strip()

    msg.attach(MIMEText(body, "plain"))

    try:
        # Connect to SMTP server and send
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(alert_email, alert_password)
        text = msg.as_string()
        server.sendmail(alert_email, ngo_email, text)
        server.quit()
        return True
    except Exception as e:
        print(f"Error sending email to {ngo_email}: {str(e)}")
        return False


def notify_ngos(
    river: str,
    predicted_kg_day: float,
    risk_score: float,
    alert_email: Optional[str] = None,
    alert_password: Optional[str] = None
) -> Dict[str, any]:
    """
    Notify all NGOs in states affected by the river about high-risk event.

    Args:
        river: River name where high-risk event detected
        predicted_kg_day: Predicted plastic leakage in kg/day
        risk_score: Computed risk score
        alert_email: Sender email (from env var if not provided)
        alert_password: Sender password (from env var if not provided)

    Returns:
        Dictionary with notification results:
        {
            "river": river name,
            "states": list of affected states,
            "ngos_notified": number of NGOs notified,
            "ngos_total": total NGOs found,
            "emails_sent": number of successful emails,
            "emails_failed": number of failed emails,
            "ngos": list of NGO emails notified
        }
    """
    # Get affected states
    states = get_states_for_river(river)

    if not states:
        return {
            "river": river,
            "states": [],
            "ngos_notified": 0,
            "ngos_total": 0,
            "emails_sent": 0,
            "emails_failed": 0,
            "ngos": []
        }

    # Get NGOs for these states
    ngos_df = get_ngos_by_states(states)

    if ngos_df.empty:
        return {
            "river": river,
            "states": states,
            "ngos_notified": 0,
            "ngos_total": 0,
            "emails_sent": 0,
            "emails_failed": 0,
            "ngos": []
        }

    # Send alerts to all NGOs
    emails_sent = 0
    emails_failed = 0
    sms_sent = 0
    sms_failed = 0
    ngo_emails = []
    ngo_phones = []

    for _, ngo_row in ngos_df.iterrows():
        ngo_email = str(ngo_row.get("email", "") or "").strip()
        ngo_phone = str(ngo_row.get("phone", "") or "").strip() if "phone" in ngo_row else ""

        if not ngo_email and not ngo_phone:
            continue

        if ngo_email:
            ngo_emails.append(ngo_email)
            success = send_email_alert(
                ngo_email,
                river,
                predicted_kg_day,
                risk_score,
                alert_email,
                alert_password,
            )

            if success:
                emails_sent += 1
            else:
                emails_failed += 1

        # Try SMS as well (optional)
        if ngo_phone:
            ngo_phones.append(ngo_phone)
            sms_ok = send_sms_alert(
                ngo_phone=ngo_phone,
                river=river,
                predicted_kg_day=predicted_kg_day,
                risk_score=risk_score,
            )
            if sms_ok:
                sms_sent += 1
            else:
                sms_failed += 1

    return {
        "river": river,
        "states": states,
        "ngos_notified": len(ngo_emails),
        "ngos_total": len(ngos_df),
        "emails_sent": emails_sent,
        "emails_failed": emails_failed,
        "sms_sent": sms_sent,
        "sms_failed": sms_failed,
        "ngos": ngo_emails,
    }
