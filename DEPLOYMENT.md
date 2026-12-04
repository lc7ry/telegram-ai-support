# Deployment (free, no-card hosting)

## Recommended first target: Enzonic Python hosting

This repository is prepared for a single small Python server that runs both the
Telegram long-polling bot and the FastAPI dashboard. The project is deliberately
kept as one deployment because the bot and dashboard share the same SQLAlchemy
database and service layer.

Enzonic currently advertises a free Python server with 512 MB RAM, 50% CPU,
10 GB SSD, no payment card, and always-on background processes. Its free server
is subject to capacity and the provider can change its terms. Check the current
plan and availability before relying on it for customer-facing support.

Provider page: https://www.enzonic.com/python

### 1. Create the server

1. Create an Enzonic account and choose its Python hosting.
2. Connect/import this GitHub repository: `lc7ry/telegram-ai-support`.
3. Select branch `deploy/free-hosting` while testing these deployment changes.
4. Select Python 3.12.
5. Set the install/build command to:

   ```bash
   python -m pip install --upgrade pip && python -m pip install -r requirements.txt
   ```

6. Set the startup command to:

   ```bash
   python run.py all --host 0.0.0.0
   ```

   The launcher reads the hosting platform's `PORT` environment variable
   automatically (and falls back to 8000).

7. If the panel provides a persistent-disk or working-directory setting, keep
   the app working directory fixed at the repository root. The SQLite database
   file is `support.db` in that directory. Do not deploy multiple replicas
   against this SQLite file.

### 2. Add environment variables

Add these in the provider's environment-variable panel. Do not commit real
secrets to GitHub.

Required:

- `APP_ENV=production`
- `DEBUG=false`
- `BOT_TOKEN` = token from @BotFather
- `SECRET_KEY` = a long random secret (at least 32 random bytes)
- `COOKIE_SECURE=true`
- `BOOTSTRAP_ADMIN_USERNAME` = your own admin username
- `BOOTSTRAP_ADMIN_EMAIL` = your email
- `BOOTSTRAP_ADMIN_PASSWORD` = a unique, strong password
- `AI_PROVIDER=none` (works without a paid AI API)
- `SUPPORT_GROUP_ID` = your general-support group's numeric ID, or `0`
- `URGENT_GROUP_ID` = your urgent-support group's numeric ID, or `0`
- `ADMIN_IDS` = comma-separated Telegram numeric IDs for bot admins
- `AGENT_IDS` = comma-separated Telegram numeric IDs for support agents (not group IDs)

Recommended:

- `APP_NAME=Customer Support`
- `SUPPORT_TIMEZONE=Asia/Baghdad`
- `LOG_LEVEL=INFO`

You can leave `DATABASE_URL` unset to use the project's SQLite default. SQLite
is suitable for this single-instance starter deployment only. Confirm that the
provider preserves files across restarts/redeploys; if its filesystem is
ephemeral, provision a persistent database/storage service before using it for
real customer records.

### 3. Verify the deployment

- Open `https://YOUR-HOST/healthz`; it should return JSON with status `ok`.
- Open `https://YOUR-HOST/login` and sign in using the bootstrap admin details.
- Send `/start` to your Telegram bot.
- Test a normal support request and an urgent request.
- Confirm normal escalations reach the general-support group and urgent requests reach the urgent-support group.
- Both support groups must be **supergroups with Topics enabled**.
- Add the bot as an administrator in both groups with **Manage Topics** permission. It needs this to create one private staff-work topic per ticket.
- Staff can type directly inside a ticket topic; the bot relays those messages to the customer and copies customer replies back into that same topic.
- Ticket topics include Close and Reopen buttons. Admins in `ADMIN_IDS` can run `/clearchat` inside a ticket topic to delete that topic and recreate a clean one for the same ticket.

The dashboard is served by the same process as the bot. Do not create a second
bot deployment with the same token: Telegram long polling should have one active
consumer for this bot token.

### 4. Important operating notes

- Free always-on hosting is not an uptime guarantee. Providers can impose
  capacity limits, restart containers, suspend inactive accounts, or change
  free-plan terms.
- The 512 MB plan is small. Keep AI provider set to `none` initially and avoid
  running extra workers or replicas in the same account.
- `AI_PROVIDER=none` uses the local rule-based classifier/knowledge base.
  Using OpenAI or another hosted LLM requires a separate provider account and
  may incur API charges.
- Back up `support.db` regularly if you use SQLite. Never store the only copy
  of customer data on an unverified ephemeral filesystem.
- Use HTTPS and keep `COOKIE_SECURE=true` in production.
- Change the bootstrap admin password immediately after the first login.
- Never paste `.env`, bot tokens, database passwords, or secret keys into
  public GitHub issues or chat messages.

## Alternative: Docker

The included `Dockerfile` runs the same combined process. Build and run it with
a persistent volume mounted at `/app` if you use SQLite:

```bash
docker build -t telegram-ai-support .
docker run --env-file .env -e DATABASE_URL=sqlite+aiosqlite:////data/support.db -p 8000:8000 -v support-data:/data telegram-ai-support
```

The image already defines the default startup command. The named volume keeps
the SQLite database outside the container's replaceable application directory.
