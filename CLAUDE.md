# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Telegram autoresponder bot using the Business/Secretary Mode API (added May 2026). When a client writes to a Telegram Business account, the bot automatically replies on behalf of the account owner. Single file: `bot.py`.

## Commands

```bash
# Start (rebuild if bot.py changed)
docker compose up -d --build

# Restart without rebuild (e.g. after .env change)
docker compose restart

# Logs (live)
docker compose logs -f

# Stop
docker compose down
```

**Syntax check before deploying:**
```powershell
python -m py_compile bot.py
```

## Architecture

Single-file bot (`bot.py`) with two handlers:

- `@dp.business_connection()` — fires when user connects/disconnects bot in Chat Automation settings. Stores `{user_id, can_reply}` in `state["connections"][conn_id]`.
- `@dp.business_message()` — fires on incoming client message. All logic runs inside `async with _state_lock` to prevent race conditions. Guards: skip if unknown connection, skip if sender is owner, skip if `can_reply=False`, skip if cooldown active. Then calls `pick_next_idx()` to select next template index (updates queue, does NOT set `last_reply`), sends via `bot.send_message(..., business_connection_id=...)`. On `TelegramBadRequest`/`TelegramForbiddenError` — rolls back the index to front of queue. On success — sets `last_reply` and saves state.

**State** (`state.json`, persisted via Docker volume):
```json
{
  "connections": {"conn_id": {"user_id": 123, "can_reply": true}},
  "replied": {
    "chat_id": {"last_reply": "2026-05-21T08:17:56", "queue": [3, 1, 5]}
  }
}
```

**Template rotation** — per-chat shuffle queue in `replied[chat_id]["queue"]`. When queue empties, reshuffles all 7 indices. Ensures client never gets same template twice until full cycle.

## Configuration

`.env` file (never commit):
```
BOT_TOKEN=...
COOLDOWN_HOURS=8   # cooldown between replies to same chat
```

## Files not committed to git

`.env` and `state.json` are in `.gitignore`. Template for env vars is `.env.example`. When deploying fresh, `state.json` must be created manually (`echo '{}' > state.json`) before first `docker compose up` — Docker bind-mount fails if the file is absent on the host.

## Key constraints

- Bot must be connected via Telegram Settings → Chat Automation with **can reply** permission enabled. Without it, `send_message` throws `BUSINESS_PEER_INVALID`.
- `allowed_updates` in `dp.start_polling()` must explicitly list `business_connection` and `business_message` — Telegram does not send them by default.
- `state.json` must exist on host before first run (Docker bind-mount fails if file is absent). Create with `echo '{}' > state.json`.
