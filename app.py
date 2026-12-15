import logging
import os
from collections import defaultdict, deque

import requests
from dotenv import load_dotenv
from flask import Flask, request
from google import genai
from google.genai import types

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

GRAPH_API_URL = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"

SYSTEM_INSTRUCTION = (
    "You are a smart, concise personal AI assistant on WhatsApp. "
    "Always reply in the same language and script the user writes in "
    "(Gujarati, Roman Gujarati, Hindi, or English). "
    "Keep replies clear, helpful, and WhatsApp-friendly."
)

# Short-term memory: last 8 messages per user (4 user + 4 assistant turns)
user_histories: dict[str, deque[types.Content]] = defaultdict(
    lambda: deque(maxlen=8)
)

# In-memory deduplication for Meta webhook retries
processed_message_ids: deque[str] = deque(maxlen=500)
processed_message_id_set: set[str] = set()

gemini_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


def is_duplicate_message(message_id: str) -> bool:
    """Return True if message_id was already processed, else record it."""
    if not message_id:
        return False
    if message_id in processed_message_id_set:
        return True
    if len(processed_message_ids) == processed_message_ids.maxlen:
        oldest = processed_message_ids.popleft()
        processed_message_id_set.discard(oldest)
    processed_message_ids.append(message_id)
    processed_message_id_set.add(message_id)
    return False


def generate_reply(sender_id: str, user_text: str) -> str:
    """Generate a Gemini response using the user's short-term conversation history."""
    if gemini_client is None:
        logger.error("GEMINI_API_KEY is not configured.")
        return "Sorry, AI service is not configured yet."

    history = user_histories[sender_id]
    history.append(
        types.Content(role="user", parts=[types.Part.from_text(text=user_text)])
    )

    try:
        response = gemini_client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=list(history),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
            ),
        )
        reply_text = (response.text or "").strip() or "Sorry, I couldn't generate a reply."
        history.append(
            types.Content(role="model", parts=[types.Part.from_text(text=reply_text)])
        )
        return reply_text
    except Exception as exc:
        logger.exception("Gemini API error for %s: %s", sender_id, exc)
        # Remove the failed user turn so history stays balanced
        if history and history[-1].role == "user":
            history.pop()
        return "Sorry, I ran into an error while thinking. Please try again."


def send_whatsapp_message(to_number: str, text: str) -> bool:
    """Send a text message via Meta WhatsApp Cloud API v21.0."""
    if not WHATSAPP_TOKEN or not PHONE_NUMBER_ID:
        logger.error("WHATSAPP_TOKEN or PHONE_NUMBER_ID is missing.")
        return False

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": text},
    }

    try:
        resp = requests.post(GRAPH_API_URL, headers=headers, json=payload, timeout=15)
        if resp.status_code >= 400:
            logger.error(
                "WhatsApp API error %s: %s", resp.status_code, resp.text
            )
            return False
        return True
    except requests.RequestException as exc:
        logger.exception("Failed to send WhatsApp message: %s", exc)
        return False


@app.get("/")
def health_check():
    return "WhatsApp AI Bot is running!", 200


@app.get("/webhook")
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token and token == VERIFY_TOKEN:
        logger.info("Webhook verified successfully.")
        return challenge or "", 200

    logger.warning("Webhook verification failed.")
    return "Forbidden", 403


@app.post("/webhook")
def handle_webhook():
    data = request.get_json(silent=True) or {}

    try:
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})

                # Ignore status updates / read receipts
                if "statuses" in value and "messages" not in value:
                    continue

                for message in value.get("messages", []):
                    msg_id = message.get("id", "")
                    if is_duplicate_message(msg_id):
                        logger.info("Skipping duplicate message %s", msg_id)
                        continue

                    if message.get("type") != "text":
                        logger.info("Ignoring non-text message type: %s", message.get("type"))
                        continue

                    sender = message.get("from", "")
                    text_body = message.get("text", {}).get("body", "").strip()
                    if not sender or not text_body:
                        continue

                    logger.info("Incoming message from %s: %s", sender, text_body)
                    reply = generate_reply(sender, text_body)
                    send_whatsapp_message(sender, reply)

    except Exception as exc:
        logger.exception("Unexpected error handling webhook: %s", exc)

    # Always return 200 OK to Meta so it doesn't retry endlessly
    return "OK", 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
