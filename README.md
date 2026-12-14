# Personal WhatsApp AI Assistant Bot (₹0 Setup)

A lightweight WhatsApp AI assistant built with **Flask**, **Gunicorn**, **Google Gemini (`gemini-2.5-flash`)**, and **Meta WhatsApp Cloud API (v21.0)**, ready for **Render Free Tier**.

## Features
- `GET /`: Health check (`"WhatsApp AI Bot is running!"`).
- `GET /webhook`: Meta webhook verification.
- `POST /webhook`: Handles incoming text messages, ignores status/read receipts, deduplicates message IDs, and keeps the last 8 messages per user in memory.
- Multi-language support: Replies in Gujarati, Roman Gujarati, Hindi, or English matching the user's message.
- `notifier.py`: CLI/helper to send proactive WhatsApp notifications.

## Local Setup
1. Copy `.env.example` to `.env` and fill in your credentials:
   - `VERIFY_TOKEN`
   - `WHATSAPP_TOKEN`
   - `PHONE_NUMBER_ID`
   - `GEMINI_API_KEY`
2. Install dependencies in a virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Run locally:
   ```bash
   python app.py
   ```

## Render Free Tier Deployment
1. Push this `whatsapp_assistant/` folder to a GitHub repository.
2. Create a new **Web Service** on [Render](https://render.com) (Free Tier).
3. Set:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
4. Add the 4 environment variables (`VERIFY_TOKEN`, `WHATSAPP_TOKEN`, `PHONE_NUMBER_ID`, `GEMINI_API_KEY`) in Render's **Environment** tab.
5. Copy your Render URL (e.g., `https://your-app.onrender.com/webhook`) into the **Meta Developer Console -> WhatsApp -> Configuration -> Webhook** and verify with your `VERIFY_TOKEN`.
