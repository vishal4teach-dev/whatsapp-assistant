import logging
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def send_notification(to_number: str, message: str) -> bool:
    """Send a proactive WhatsApp text notification via Meta Cloud API v21.0."""
    token = os.getenv("WHATSAPP_TOKEN", "")
    phone_number_id = os.getenv("PHONE_NUMBER_ID", "")

    if not token or not phone_number_id:
        logger.error("WHATSAPP_TOKEN or PHONE_NUMBER_ID is not set.")
        return False

    url = f"https://graph.facebook.com/v21.0/{phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": message},
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=15)
        if resp.status_code >= 400:
            logger.error("Notification failed (%s): %s", resp.status_code, resp.text)
            return False
        logger.info("Notification sent to %s", to_number)
        return True
    except requests.RequestException as exc:
        logger.exception("Error sending notification: %s", exc)
        return False


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python notifier.py <recipient_phone_with_country_code> <message>")
        sys.exit(1)

    recipient = sys.argv[1]
    body = " ".join(sys.argv[2:])
    success = send_notification(recipient, body)
    sys.exit(0 if success else 1)
