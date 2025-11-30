
"""
Notification / WhatsApp tools for HUMS alerts.

This module is written so that it works even if you **don't** have a real
WhatsApp integration yet.  By default it just logs alerts to stdout and
appends them to a local `notifications.log` file so that your agents have
a tangible side-effect to point at during demos.

If you want to wire in a real provider (Twilio, Meta WhatsApp Cloud API,
etc.), you can plug that logic into `send_whatsapp_alert` where indicated.
"""

from __future__ import annotations

import datetime as _dt
import os
from pathlib import Path
from typing import Any, Dict


LOG_PATH = Path(__file__).resolve().parents[1] / "notifications.log"


def _write_log_line(line: str) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def send_whatsapp_alert(phone_number: str, message: str) -> Dict[str, Any]:
    """Send (or simulate) a WhatsApp alert for a pump anomaly.

    Designed as an ADK function tool for the *warning agent*.

    Args:
        phone_number:
            Destination phone number in international format. For example:
            "+919876543210".  This is **not** validated here, so your agent
            should ensure it is a sensible number before calling.
        message:
            The full message body to send to the operator, including any
            HUMS diagnosis, recommended actions, or severity level.

    Returns:
        A dictionary describing what was done, which the agent can read and
        include in its own response to the user.
    """
    timestamp = _dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"

    # --- Default behaviour: just log to file + stdout --------------------
    log_line = f"[{timestamp}] TO {phone_number}: {message}"
    print(log_line)
    _write_log_line(log_line)

    status = "logged_only"

    # --- OPTIONAL: real provider integration -----------------------------
    #
    # If you want to integrate Twilio / Meta WhatsApp Cloud API, you can
    # add something like:
    #
    #   account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    #   auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    #   from_number = os.getenv("TWILIO_WHATSAPP_FROM")
    #
    #   if account_sid and auth_token and from_number:
    #       from twilio.rest import Client
    #       client = Client(account_sid, auth_token)
    #       client.messages.create(
    #           from_=f"whatsapp:{from_number}",
    #           to=f"whatsapp:{phone_number}",
    #           body=message,
    #       )
    #       status = "sent_via_twilio"
    #
    # Keep the return shape the same so upstream code does not change.

    return {
        "status": status,
        "phone_number": phone_number,
        "message": message,
        "timestamp": timestamp,
    }
