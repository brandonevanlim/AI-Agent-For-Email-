# 📬 Email Summary Agent — Setup Guide

## Overview
This agent checks your Gmail every 6 hours, summarizes emails from specific
senders using Claude AI, and sends the summary to your Telegram.

---

## Step 1 — Install Python dependencies

```bash
pip install -r requirements.txt
```

---

## Step 2 — Set up Gmail API

1. Go to https://console.cloud.google.com
2. Create a new project (e.g. "Email Agent")
3. Go to **APIs & Services → Enable APIs**
4. Search for and enable **Gmail API**
5. Go to **APIs & Services → Credentials**
6. Click **Create Credentials → OAuth 2.0 Client ID**
   - Application type: **Desktop App**
7. Download the JSON file and rename it to **`credentials.json`**
8. Place `credentials.json` in the same folder as `agent.py`

> ⚠️ First run will open a browser to authorize Gmail access.
> After that, a `token.pickle` file saves your login automatically.

---

## Step 3 — Get your Claude API key

1. Go to https://console.anthropic.com
2. Click **API Keys → Create Key**
3. Copy the key → paste into `.env` as `ANTHROPIC_API_KEY`

---

## Step 4 — Create a Telegram Bot

1. Open Telegram, search for **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy the **bot token** → paste into `.env` as `TELEGRAM_BOT_TOKEN`

**Get your Chat ID:**
1. Search for **@userinfobot** on Telegram
2. Send `/start` — it will reply with your Chat ID
3. Paste it into `.env` as `TELEGRAM_CHAT_ID`

---

## Step 5 — Configure your .env file

```bash
cp .env.example .env
```

Edit `.env` and fill in all four values:

```
ANTHROPIC_API_KEY=sk-ant-...
TELEGRAM_BOT_TOKEN=123456:ABC-...
TELEGRAM_CHAT_ID=987654321
WATCHED_SENDERS=boss@company.com,newsletter@example.com
```

---

## Step 6 — Run the agent

```bash
python agent.py
```

The agent will:
- ✅ Run immediately on startup
- ✅ Then automatically repeat every 6 hours
- ✅ Send results (or "no new emails") to Telegram each time

---

## Running 24/7 (optional)

### Option A — Keep terminal open with `screen`
```bash
screen -S email-agent
python agent.py
# Press Ctrl+A then D to detach
```

### Option B — Run as a background service (Linux)
Create `/etc/systemd/system/email-agent.service`:
```ini
[Unit]
Description=Email Summary Agent

[Service]
WorkingDirectory=/path/to/email_agent
ExecStart=/usr/bin/python3 agent.py
Restart=always

[Install]
WantedBy=multi-user.target
```
Then run:
```bash
sudo systemctl enable email-agent
sudo systemctl start email-agent
```

### Option C — Deploy to Railway / Render (free cloud hosting)
- Push this folder to a GitHub repo
- Connect the repo to Railway.app or Render.com
- Add your `.env` variables in the platform's dashboard
- Deploy — it runs forever in the cloud ☁️

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `credentials.json not found` | Download from Google Cloud Console |
| `Token expired` | Delete `token.pickle` and re-run to re-authorize |
| Telegram message not received | Double-check bot token and chat ID |
| No emails found | Verify sender emails in `WATCHED_SENDERS` are exact matches |

---

## Example Telegram Output

```
📬 Email Summary — Apr 30, 09:00
_3 email(s) from watched senders_

--- Email 1 ---
📧 boss@company.com | Q2 Report Due
📝
• Q2 financial report deadline is Friday
• Needs sign-off from all department heads
• Template shared in Google Drive
⚡ Action: Submit your section by Thursday EOD

...
```