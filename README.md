# Telegram AI Customer Support System

A production-oriented customer-support platform for Telegram: an AI assistant, an
urgency classifier, a ticket queue, and a premium dark admin dashboard — all
backed by a single database so the bot and the dashboard never disagree.

> **Status:** built in phases. See [Build status](#build-status) at the bottom.

---

## 1. Architecture

```
                    ┌───────────────────────────────┐
   Telegram users ──▶│  aiogram 3 bot (long polling) │──┐
                    │  handlers · middlewares · i18n │  │
                    └───────────────────────────────┘  │
                                                        │  (shared service layer)
   Support agents ──▶  Telegram admin group / commands ─┤
                                                        ▼
   Admins ───▶ ┌───────────────────────────────┐   ┌──────────────────────────┐
               │  FastAPI backend + dashboard  │◀─▶│  services/ (tickets, users│
               │  Jinja + REST + WebSocket      │   │  agents, notifications,   │
               │  session auth + CSRF + RBAC    │   │  analytics, audit …)      │
               └───────────────────────────────┘   └──────────────────────────┘
                          │                                     │
                          ▼                                     ▼
                   ┌───────────────────────────────────────────────────┐
                   │  SQLAlchemy 2.0 (async) → PostgreSQL / SQLite      │
                   │  Alembic migrations                               │
                   └───────────────────────────────────────────────────┘
                                        │
                                        ▼
                   ┌───────────────────────────────────────────────────┐
                   │  ai/  LLM provider (interchangeable) + rule engine │
                   │  classifier · assistant · knowledge-base retrieval │
                   └───────────────────────────────────────────────────┘
```

**Design rules**

- The bot, the API and background jobs all talk through the **same service layer**
  and the same models — one source of truth.
- **AI is optional.** With `AI_PROVIDER=none` everything still works using the
  rule-based classifier and knowledge-base keyword search.
- **Never invent facts.** The assistant answers only from the approved knowledge
  base; below the confidence threshold it escalates to a human.
- Secrets live only in `.env`; nothing is hard-coded.

---

## 2. Project structure

```
support-system/
├─ run.py                        # single entry point (initdb/migrate/api/bot/all)
├─ requirements.txt  alembic.ini  pytest.ini  .env.example
├─ bot/                          # aiogram 3 Telegram bot
│  ├─ handlers/                  #   start, support, urgent, tickets, admin routers
│  ├─ keyboards.py               #   reply & inline keyboards (menu, CSAT, …)
│  ├─ middlewares.py             #   DB session, user, anti-spam, support hours
│  ├─ filters.py                 #   IsAdmin / IsAgent filters
│  ├─ states.py                  #   FSM states
│  ├─ i18n.py                    #   en / ar / ckb translations
│  ├─ services.py                #   intake, alerts, notification delivery
│  ├─ jobs.py                    #   SLA + follow-up maintenance jobs
│  └─ main.py                    #   dispatcher assembly + entry point
├─ backend/                      # FastAPI application
│  ├─ main.py                    #   app factory (lifespan seeds the DB)
│  ├─ deps.py                    #   DB session, dashboard auth, CSRF, RBAC
│  ├─ routers/                   #   auth.py · pages.py · api.py · ws.py
│  ├─ services/                  #   tickets, users, agents, notifications,
│  │                             #   analytics, audit, security, rbac, settings …
│  ├─ templates/                 #   Jinja2 dashboard templates (dark theme)
│  ├─ static/{css,js}/           #   dashboard.css + dashboard.js (charts, WS)
│  ├─ schemas.py  serializers.py  templating.py  websocket.py
├─ database/                     # models, session, migrations, seed
│  ├─ base.py  models.py  session.py  create_tables.py
│  └─ migrations/                #   Alembic env + versions
├─ ai/                           # classifier · assistant · knowledge_base ·
│                                # provider (interchangeable LLM) · prompts
├─ config/                       # settings (pydantic-settings) + logging
├─ tests/                        # pytest suite (classifier, services, RBAC, API)
├─ logs/                         # rotating log files
└─ README.md
```

---

## 3. Database

Thirteen tables, all with indexes, timestamps and FKs (see `database/models.py`):

| Table | Purpose |
|---|---|
| `users` | Telegram customers, language, ban/abuse state |
| `administrators` | dashboard logins, role (owner/admin/agent) |
| `support_agents` | Telegram-side staff, availability, capacity |
| `ticket_categories` | categorisation |
| `tickets` | the queue: status, priority, urgency, SLA, assignment, duplicate link |
| `messages` | full conversation + internal notes + AI metadata |
| `ticket_assignments` | assignment history |
| `ticket_status_history` | every status change, who + why |
| `customer_feedback` | 1–5 satisfaction rating per closed ticket |
| `knowledge_base` | approved Q/A the AI may quote |
| `notifications` | outbound notifications and their delivery state |
| `system_settings` | runtime key/value configuration |
| `audit_logs` | who did what, when, from where |

Enums (`TicketStatus`, `TicketPriority`, `AdminRole`, …) are stored as portable
`VARCHAR + CHECK` so the same schema runs on SQLite and PostgreSQL.

---

## 4. Quick start (Windows)

```powershell
cd support-system

# 1. virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. configuration
Copy-Item .env.example .env
notepad .env            # set BOT_TOKEN, ADMIN_IDS, SECRET_KEY, AI_* …

# 4. database (SQLite for local development)
python run.py initdb

# 5. run
python run.py api       # http://127.0.0.1:8000  (admin dashboard)
python run.py bot       # Telegram bot
python run.py all       # both together
```

### Using PostgreSQL instead of SQLite

```env
DATABASE_URL=postgresql+asyncpg://support:password@localhost:5432/support
```

Then create the schema with the bundled initial migration instead of `initdb`:

```powershell
alembic upgrade head                # apply the initial schema
python run.py initdb --no-create    # seed categories/settings + bootstrap admin
```

The repository ships one generated revision
(`database/migrations/versions/*_initial_schema.py`, 13 tables). After changing
`database/models.py`, generate a new one with
`alembic revision --autogenerate -m "your change"`.

On first `initdb` a bootstrap **owner** administrator is created from
`BOOTSTRAP_ADMIN_*` in `.env`. Change that password after the first login.

---

## 5. Configuration

Everything is environment driven — see [`.env.example`](.env.example).
Key groups: Telegram, web/sessions, bootstrap admin, AI provider, support hours,
rate limiting, SLA, logging.

AI is interchangeable: `AI_PROVIDER` accepts `openai`, `openrouter`, `ollama`,
`azure` or `none`. With `none`, the rule-based classifier and keyword knowledge
search are used — the platform stays fully functional.

---

## 6. Customer & admin features

**Customer (Telegram):** Ask a Question (AI from the knowledge base, automatic
escalation to a human), Urgent Support (immediate escalation to the private
support group), My Tickets, FAQ, Contact Support, Check Ticket Status and
Language Settings; text, photo, document, voice and video messages; automatic
acknowledgement; CSAT rating after a ticket closes; English / Arabic / Sorani
Kurdish.

**Staff (Telegram):** `/admin /stats /tickets /urgent /assign /reply /close /
reopen /ban /unban /broadcast /agents /help` — every command is permission
checked (`IsAgent` / `IsAdmin`) and audit-logged. Urgent alerts include the
customer id, username, name, message, time and urgency reason, with a
**Take ownership** button.

**Dashboard:** Overview · Ticket Management · Customer Management · Analytics ·
Knowledge Base · Settings · Agents · Audit Log — dark theme, live via WebSocket,
session auth + CSRF + RBAC.

---

## 7. Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The suite (23 tests) covers the rule-based classifier (multilingual urgency),
the service layer (users, ticket lifecycle, duplicate detection, feedback, bans,
bootstrap admin), the RBAC matrix, and the HTTP layer (auth redirects, login
flow, CSRF-guarded API and every dashboard page). It runs against a throw-away
SQLite database and needs no network access or bot token.

---

## 8. Build status

- [x] **Phase 1** — scaffold, config, CLI, docs
- [x] **Phase 2** — database models, async session, Alembic, seed
- [x] **Phase 3** — AI service (classifier, assistant, knowledge base)
- [x] **Phase 4** — core services layer
- [x] **Phase 5** — FastAPI backend + auth + REST + WebSocket
- [x] **Phase 6** — Telegram bot (handlers, keyboards, i18n, admin commands)
- [x] **Phase 7** — admin dashboard (templates, CSS, JS, charts)
- [x] **Phase 8** — wiring, background jobs (SLA, follow-ups, reminders)
- [x] **Phase 9** — tests
- [x] **Phase 10** — end-to-end verification + initial Alembic revision
