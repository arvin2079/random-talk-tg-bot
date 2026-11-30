# Random Talk bot

A Persian Telegram bot that connects strangers through questions. Users write a bio and create quizzes:
their own questions, their own answers, and how many correct answers are needed to pass. Other users
get these quizzes at random, with no hint of who wrote them. An AI model (through OpenRouter) checks
whether each answer means the same as the owner's answer. If someone passes, both people get each
other's Telegram contact and bio. No messages go through the bot.

Users can save a quiz with 🔖 to answer it later. Each user can answer a given quiz only once, ever.

**Stack:** Python 3.12 · aiogram 3 · PostgreSQL · Redis · Docker Compose.

## Run it on a server

```bash
cp .env.example .env && chmod 600 .env
# Fill in BOT_TOKEN, ADMIN_IDS and OPENROUTER_API_KEY.
# Generate both passwords with: openssl rand -hex 32
docker compose up -d --build
docker compose logs -f bot
```

- Database migrations run automatically every time the bot starts.
- The bot uses long polling, so the server needs no open ports.
- Postgres and Redis sit on an internal Docker network and can't be reached from outside.
- A compressed backup (`pg_dump`) is written to `./backups` every day and kept for 14 days. To restore one:
  `docker compose exec -T postgres pg_restore -U randomtalk -d randomtalk --clean < backups/<file>.dump`

### Admin panel

Send `/admin` to the bot. Only the user IDs listed in `ADMIN_IDS` can open it. From there you can:

- **Required chats:** add or remove the channels and groups users must join before they can use the
  bot. The bot has to be an admin in each one.
- **Settings:** daily limits, quiz size limits, report thresholds, the AI model, and a daily cap on AI calls.
  Changes take effect immediately.
- **Other tools:** stats, a message to all users, finding a user (ban or unban them, change their sex, delete
  their quizzes), and the list of reports.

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
| `bot/handlers/` | Message and button handlers. `admin/` holds the admin panel. |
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
- `/delete` removes a user's personal data. A minimal record stays so bans and the one-time sex
  choice still apply.
