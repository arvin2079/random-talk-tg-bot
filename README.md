# GapQuiz bot

A Persian Telegram bot that connects strangers through questions. Users write a bio and create quizzes:
their own questions, their own answers, and how many correct answers are needed to pass. Other users
get these quizzes at random, with no hint of who wrote them. An AI model (through OpenRouter) checks
whether each answer means the same as the owner's answer (default model: `typesafe/jev-router`). If someone passes, both people get each
other's Telegram contact and bio. No messages go through the bot.

Signup: sex, province (optional, all 31 Iranian provinces), bio. Quiz filters by sex and by province (multi-select) default to "all" and are set in the profile.
The quiz card shows the owner's bio and the quiz's attempt counts before you choose to answer.
- **Attempts:** each user can answer a quiz up to N times (dashboard setting, default 2).
  Passing, or an admin revoking a result, ends their chances on that quiz.
- **📜 History:** lists every quiz you answered, with a 🔁 button wherever you still have attempts left.
- **🔖 Save for later:** keeps a quiz in your saved list to answer it later.
- **🔗 Share links:** every quiz has a link (`t.me/<bot>?start=q_<code>`) its owner can post anywhere.
  People who open it go through the join gate and signup, then land on that quiz. The code is
  random, so quizzes can't be found by guessing numbers.

**Stack:** Python 3.12 · aiogram 3 · PostgreSQL · Redis · Docker Compose.

## Run it on a server

```bash
cp .env.example .env && chmod 600 .env
# Fill in BOT_TOKEN, OPENROUTER_API_KEY, DASHBOARD_USERNAME and DASHBOARD_PASSWORD_HASH (see below).
# Generate both passwords with: openssl rand -hex 32
docker compose up -d --build
docker compose logs -f bot
```

- Database migrations run automatically every time the bot starts.
- The bot uses long polling, so the server needs no open ports.
- Postgres and Redis sit on an internal Docker network and can't be reached from outside.
- A compressed backup (`pg_dump`) is written to `./backups` every day and kept for 14 days. To restore one:
  `docker compose exec -T postgres pg_restore -U gapquiz -d gapquiz --clean < backups/<file>.dump`

### Admin dashboard (web)

The bot has no admin commands. Everything is managed from a web dashboard, which runs as its own
container next to the bot.

1. **Set a login.** Pick a username, then create the password hash and put both in `.env`:
   ```bash
   docker compose run --rm --no-deps dashboard python -m dashboard.passwd
   # DASHBOARD_USERNAME=admin
   # DASHBOARD_PASSWORD_HASH=scrypt:...
   ```
2. **Open it.** The dashboard listens only on the server's localhost (`127.0.0.1:8080`), so it is
   not on the internet. Reach it through an SSH tunnel from your computer:
   ```bash
   ssh -L 8080:localhost:8080 you@your-server
   # then open http://localhost:8080
   ```
   **Optional public HTTPS:** point a domain at the server, then set `DASHBOARD_DOMAIN` and
   `DASHBOARD_TRUST_PROXY=true` in `.env` and run `docker compose --profile https up -d`.
   Caddy gets a certificate automatically.

What it manages:
- **Required chats:** channels and groups users must join (the bot must be an admin in each).
- **Settings:** daily limits, quiz limits, the save-for-later limit, report thresholds, the AI model,
  and a daily cap on AI calls. Changes reach the bot within a minute.
- **Quizzes:** every quiz with its questions and the owner's correct answers, plus every attempt:
  who answered, what they wrote for each question, the AI's verdict, and the score.
  **Revoke** removes that user's unlock on the quiz (from both people's lists) and takes back its
  points. The user still can't answer that quiz again. Contact messages already delivered can't be un-sent.
  Quizzes can also be hidden, shown again, or deleted.
- **Users:** search, ban or unban, change sex, see their quizzes and the quizzes they answered, dismiss reports.
  Ban/unban buttons also appear next to users on the quiz, user-list and reports pages.
- **Reports, stats, and a text message to all users.**

**Login protection:**
- **Wrong-then-right rule:** after any wrong password, the next correct password is rejected with
  the same "wrong" message; only a second correct entry in a row logs in. Someone working through a
  password list who hits the right one sees "wrong" and moves on. The rule applies across all IPs.
- **Lockout:** 5 failed attempts from one IP lock it out for 15 minutes, and every failure is slowed down.
- **Alerts:** each successful login and each lockout is sent to `ADMIN_ALERT_CHAT_ID` on Telegram.
- **Password storage:** only a scrypt hash is kept. Sessions live on the server, the cookies are
  HttpOnly, Secure and SameSite=Strict, and sessions expire after 30 minutes idle or 8 hours total.
- **Page safety:** every form has a CSRF token, and a strict content security policy with no
  JavaScript is enforced.

If you open the dashboard over plain HTTP on an address other than `localhost`, set
`DASHBOARD_COOKIE_SECURE=false`, or the browser won't keep you logged in. Prefer the SSH tunnel or HTTPS.

## Development

```bash
uv sync
uv run pytest                 # unit tests on SQLite
TEST_DATABASE_URL=postgresql+asyncpg://u:p@localhost/throwaway uv run pytest tests/test_matching.py
uv run ruff check . && uv run mypy bot
uv run alembic revision --autogenerate -m "..."   # after changing bot/db/models.py (needs DATABASE_URL)
```

## Layout

| Path | Contents |
|---|---|
| `bot/main.py` | Entrypoint: wires everything together and starts polling. |
| `bot/strings_fa.py` | All Persian text the bot shows. |
| `bot/handlers/` | Message and button handlers. |
| `dashboard/` | Web admin dashboard: FastAPI app, login security, templates. |
| `bot/middlewares/` | Code that runs before every handler: private chats only, rate limits, DB session, user and ban check, required-channel check, signup check. |
| `bot/services/` | AI judge, quiz matching, daily limits, membership checks, text cleanup and validation, points and levels. |
| `bot/repo/` | Database queries and the runtime settings. |

## Security notes

- Secrets live only in `.env`, which git ignores. They are removed from every log line.
- Every button press is re-checked on the server: who owns the quiz, whether the user may take it,
  and how much of their daily limit is left.
- Player answers are sent to the AI as JSON data, never as instructions, and its reply must match a
  strict format. If judging fails, the attempt doesn't count against the user's daily limit.
- All user text is HTML-escaped before the bot sends it. Bios and questions can't contain links or @mentions.
- **Soft deletion only.** Deleting an account, deleting a quiz, un-saving a quiz, and removing a
  connection (🗑 in «🔓 آشنایی‌ها») never remove rows. Data is hidden from users, so it feels gone
  to them, but it stays in the database and admins still see it on the dashboard.
  - Re-signing up after deleting an account starts fresh.
  - Bans, blocks, attempt counts and the one-time sex choice stay in force.
