# Professional Telegram Userbot Framework

A modular, plugin-based **userbot** for real Telegram accounts, built on
Telethon (MTProto), FastAPI, PostgreSQL, and Redis. Designed to automate
*your own* Telegram account — profile updates, auto-replies, scheduled
tasks — behind a small web dashboard, with an internal "Diamond" credit
system for gating paid features.

> **Read this before deploying:** running automation on a personal
> Telegram account (a "self-bot" / userbot) sits outside what Telegram's
> Bot API is designed for and can trigger anti-flood or anti-spam action
> on the account if you push too hard. Keep the internal rate limiter
> enabled, avoid mass-messaging behavior, and review Telegram's Terms of
> Service for your use case before running this against a production
> account.

## What's included

| Area | Status |
|---|---|
| MTProto login (phone → code → 2FA) & encrypted multi-session storage | ✅ implemented |
| Plugin architecture (`BaseModule`, registry, per-account enable/disable) | ✅ implemented |
| Clock Module (live clock in profile name/bio) | ✅ implemented |
| Auto Reply Module (rules, blacklist/whitelist, cooldown) | ✅ implemented |
| Diamond wallet + transaction ledger | ✅ implemented |
| Payment service + gateway interface | ✅ interface + manual/offline gateway — **wire in a real provider (Stripe, Zarinpal, ...) before accepting real payments** |
| Scheduler engine (interval & cron, DB-backed) | ✅ implemented |
| FastAPI dashboard API (auth, sessions, plugins, wallet, logs) | ✅ implemented |
| Minimal static dashboard UI | ✅ reference implementation — replace with a real frontend for production use |
| Internal Redis-backed rate limiter | ✅ implemented (wire into modules that send messages/actions) |
| Session encryption, password hashing, JWT, role/permission system | ✅ implemented |
| Docker / docker-compose | ✅ implemented |
| Alembic migrations | ⚠️ not included — `init_models()` auto-creates tables for dev only; **add Alembic before production** |
| Unit tests | ✅ core logic covered (rate limiter, clock module, diamond ledger) — add more as you extend modules |

## Project layout

```
telegram_userbot/
├── app/
│   ├── core/          # settings, logging
│   ├── telegram/      # Telethon client manager + phone-login auth flow
│   ├── modules/        # plugin base class + built-in modules (clock, auto_reply)
│   ├── database/       # SQLAlchemy models, session factory, CRUD helpers
│   ├── api/             # FastAPI app, routes, schemas, deps
│   ├── dashboard/      # static reference UI
│   ├── payments/       # gateway interface + payment service
│   ├── scheduler/      # APScheduler-based task engine
│   ├── security/       # encryption, JWT/password auth, permissions
│   └── utils/          # exceptions, rate limiter
├── scripts/
│   └── bootstrap.py    # create tables, seed plugins, create first owner user
├── tests/
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Getting started (local, Docker)

1. Get `api_id` / `api_hash` from <https://my.telegram.org>.
2. Copy the environment template and fill it in:
   ```bash
   cp .env.example .env
   python -c "from app.security.encryption import SessionCipher; print(SessionCipher.generate_key())"
   # paste the output into SESSION_ENCRYPTION_KEY in .env
   ```
3. Build and start:
   ```bash
   docker compose up --build -d
   ```
4. Bootstrap the database (creates tables, seeds plugins, creates your dashboard login):
   ```bash
   docker compose exec app python -m scripts.bootstrap --email you@example.com --password "a-strong-password"
   ```
5. Open the dashboard at `http://localhost:8000/dashboard`, log in, and use
   `POST /api/sessions/request-code` + `/submit-code` to connect a real
   Telegram account (interactive docs at `http://localhost:8000/docs`).

## Running without Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# start Postgres + Redis yourself, then:
python -m scripts.bootstrap --email you@example.com --password "..."
uvicorn app.api.main:app --reload
```

## Adding a new plugin module

1. Create `app/modules/<name>_module.py`, subclass `BaseModule`, implement
   `on_enable` / `on_disable` (and optionally `run_once` for
   scheduler-driven modules, or `handle_event` for reactive ones).
2. Decorate the class with `@register_module`.
3. Import it in `app/modules/__init__.py`.
4. Re-run `scripts/bootstrap.py` (or insert a `Plugin` row manually) so it
   shows up in the dashboard/API with its diamond cost.

No other code needs to change — the registry, module manager, and
scheduler all discover modules dynamically.

## Security notes

- Telegram session strings are encrypted at rest with Fernet
  (`SESSION_ENCRYPTION_KEY`) and only ever decrypted in memory.
- Rotate `SECRET_KEY` and `SESSION_ENCRYPTION_KEY` per deployment — never
  commit real values.
- `docker-compose.yml` ships Postgres/Redis without external ports beyond
  what's declared; lock this down further with firewall rules on a real VPS.
- Put a reverse proxy (nginx/Caddy) with TLS in front of the API in production.

## License

Add a license of your choice (MIT/Apache-2.0 are common for this kind of tooling).
