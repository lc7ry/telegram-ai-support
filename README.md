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
├─ bot/                     # aiogram 3 Telegram bot
│  ├─ handlers/             #   command / callback / message routers
│  ├─ keyboards/            #   reply & inline keyboards
│  ├─ middlewares/          #   auth, rate-limit, i18n, DB session
│  ├─ services/             #   bot-specific helpers
│  ├─ filters/              #   custom filters (admin, agent)
│  ├─ locales/              #   en / ar / ckb translations
│  └─ main.py               #   bot entry point
├─ backend/                 # FastAPI application
│  ├─ api/                  #   app factory, dependencies
│  ├─ routes/               #   REST + dashboard (+ WebSocket) routers
│  ├─ schemas/              #   Pydantic models
│  ├─ services/             #   tickets, users, agents, notifications, security …
│  └─ main.py
├─ dashboard/               # admin UI
│  ├─ templates/            #   Jinja2 templates
│  └─ static/{css,js,img}/  #   dark premium theme + charts
├─ database/                # models, session, migrations, seed
│  ├─ base.py  models.py  session.py  create_tables.py
│  └─ migrations/           #   Alembic env + versions
├─ ai/                      # classifier · assistant · knowledge_base
├─ config/                  # settings (pydantic-settings)
├─ tests/                   # pytest suite
├─ logs/                    # rotating log files
├─ .env.example
├─ alembic.ini
├─ requirements.txt
├─ run.py                   # single entry point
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

Then create the schema with migrations instead of `initdb`:

```powershell
alembic revision --autogenerate -m "init"
alembic upgrade head
python run.py initdb --no-create   # seed defaults only
```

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

## 6. Build status

- [x] **Phase 1** — scaffold, config, CLI, docs
- [x] **Phase 2** — database models, async session, Alembic, seed
- [x] **Phase 3** — AI service (classifier, assistant, knowledge base)
- [x] **Phase 4** — core services layer
- [ ] **Phase 5** — FastAPI backend + auth + REST + WebSocket
- [ ] **Phase 6** — Telegram bot (handlers, keyboards, i18n, admin commands)
- [ ] **Phase 7** — admin dashboard (templates, CSS, JS, charts)
- [ ] **Phase 8** — wiring, background jobs (SLA, follow-ups, reminders)
- [ ] **Phase 9** — tests
- [ ] **Phase 10** — end-to-end verification
