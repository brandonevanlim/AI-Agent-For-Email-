"""
Gmail → Claude AI → Telegram Email Summary Agent
Runs every 6 hours, summarizes emails from the last 24 hours.
"""

import os
import base64
import json
import time
import schedule
import requests
from datetime import datetime, timedelta, timezone
from email import message_from_bytes
from dotenv import load_dotenv

# Gmail API
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import pickle

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────

GROQ_API_KEY        = os.getenv("GROQ_API_KEY")
TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID")

# Senders to monitor — edit this list!
WATCHED_SENDERS = os.getenv("WATCHED_SENDERS", "").split(",")
# e.g. WATCHED_SENDERS = ["boss@company.com", "newsletter@example.com"]

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
CHECK_HOURS  = 24   # look back window
SCHEDULE_HRS = 6    # how often to run

# ── Gmail ─────────────────────────────────────────────────────────────────────

def get_gmail_service():
    creds = None
    if os.path.exists("token.pickle"):
        with open("token.pickle", "rb") as f:
            creds = pickle.load(f)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json", GMAIL_SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open("token.pickle", "wb") as f:
            pickle.dump(creds, f)

    return build("gmail", "v1", credentials=creds)


def fetch_emails(service):
    """Fetch emails from watched senders in the last 24 hours."""
    since = (datetime.now(timezone.utc) - timedelta(hours=CHECK_HOURS)).strftime("%Y/%m/%d")

    # Build sender query
    sender_query = " OR ".join([f"from:{s.strip()}" for s in WATCHED_SENDERS if s.strip()])
    query = f"({sender_query}) after:{since}"

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Searching: {query}")

    results = service.users().messages().list(userId="me", q=query).execute()
    messages = results.get("messages", [])

    emails = []
    for msg in messages:
        data = service.users().messages().get(
            userId="me", id=msg["id"], format="raw"
        ).execute()

        raw = base64.urlsafe_b64decode(data["raw"].encode("ASCII"))
        email_msg = message_from_bytes(raw)

        subject = email_msg.get("Subject", "(No Subject)")
        sender  = email_msg.get("From", "Unknown")
        date    = email_msg.get("Date", "Unknown")
        body    = extract_body(email_msg)

        emails.append({
            "subject": subject,
            "sender":  sender,
            "date":    date,
            "body":    body[:3000]  # cap to avoid huge prompts
        })

    return emails


def extract_body(email_msg):
    """Extract plain text body from email."""
    body = ""
    if email_msg.is_multipart():
        for part in email_msg.walk():
            if part.get_content_type() == "text/plain":
                try:
                    body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                    break
                except Exception:
                    pass
    else:
        try:
            body = email_msg.get_payload(decode=True).decode("utf-8", errors="ignore")
        except Exception:
            body = str(email_msg.get_payload())
    return body.strip()


# ── AI Summarization ──────────────────────────────────────────────────────────

def summarize_emails(emails):
    """Use Groq to summarize a list of emails."""
    from groq import Groq

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    email_text = ""
    for i, e in enumerate(emails, 1):
        email_text += f"""
--- Email {i} ---
From:    {e['sender']}
Date:    {e['date']}
Subject: {e['subject']}
Body:
{e['body']}
"""

    prompt = f"""You are an email assistant. Summarize the following emails clearly and concisely.

For each email, provide:
- 📧 Sender & Subject
- 📝 Key points (2-4 bullet points)
- ⚡ Action required (if any)

Keep the total summary under 600 words. Use simple language.

EMAILS:
{email_text}
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}]
    )

    return response.choices[0].message.content


# ── Telegram ──────────────────────────────────────────────────────────────────

def send_telegram(message, use_markdown=True):
    """Send a message via Telegram bot."""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    # Telegram has a 4096 char limit per message
    chunks = [message[i:i+4000] for i in range(0, len(message), 4000)]

    for chunk in chunks:
        payload = {"chat_id": TELEGRAM_CHAT_ID, "text": chunk}
        if use_markdown:
            payload["parse_mode"] = "Markdown"

        resp = requests.post(url, json=payload)

        # If Markdown parsing fails, retry as plain text
        if not resp.ok:
            print(f"Telegram error (markdown): {resp.text}")
            plain_payload = {"chat_id": TELEGRAM_CHAT_ID, "text": chunk}
            resp = requests.post(url, json=plain_payload)
            if not resp.ok:
                print(f"Telegram error (plain): {resp.text}")

        time.sleep(0.5)


# ── Main job ──────────────────────────────────────────────────────────────────

def run_agent():
    print(f"\n{'='*50}")
    print(f"  Running agent at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}")

    try:
        service = get_gmail_service()
        emails  = fetch_emails(service)

        if not emails:
            print("No new emails found from watched senders.")
            send_telegram("📭 *Email Summary*\n\nNo new emails from your watched senders in the last 24 hours.")
            return

        print(f"Found {len(emails)} email(s). Summarizing...")
        summary = summarize_emails(emails)

        header  = f"📬 *Email Summary — {datetime.now().strftime('%b %d, %H:%M')}*\n"
        header += f"_{len(emails)} email(s) from watched senders_\n\n"
        send_telegram(header + summary)

        print("Summary sent to Telegram ✅")

    except Exception as e:
        err_msg = f"❌ Email agent error: {str(e)}"
        print(err_msg)
        send_telegram(err_msg, use_markdown=False)


# ── Scheduler ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("🤖 Email Summary Agent starting...")
    print(f"   Watching senders: {WATCHED_SENDERS}")
    print(f"   Schedule: every {SCHEDULE_HRS} hours\n")

    # Run immediately on start
    run_agent()

    # Then schedule every 6 hours
    schedule.every(SCHEDULE_HRS).hours.do(run_agent)

    while True:
        schedule.run_pending()
        time.sleep(60)
