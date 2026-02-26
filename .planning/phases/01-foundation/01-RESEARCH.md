# Phase 1: Foundation - Research

**Researched:** 2026-02-26
**Domain:** Python Telegram bot with aiogram 3, access control middleware, SQLite persistence
**Confidence:** HIGH

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| ACC-01 | Only whitelisted Telegram user IDs can interact with the bot | BaseMiddleware pattern: reject events from non-whitelisted user_id before reaching handlers |
| ACC-02 | Admin can add users to whitelist via `/adduser` command without redeploying | Store whitelist in SQLite (aiosqlite); `/adduser` handler writes new row; no restart needed |
| ACC-03 | Bot tracks and reports usage stats per user (CVs generated) | `users` table with `cvs_generated` counter column; admin `/stats` command queries it |
</phase_requirements>

## Summary

Phase 1 builds the minimal running skeleton: an aiogram 3 bot that boots, rejects unknown users, allows an admin to manage the whitelist at runtime, and persists all state to SQLite so nothing is lost on restart. The stack is already decided (Python 3.12 + aiogram 3.25 + SQLite via aiosqlite); this phase does not use Redis yet — FSM state persistence via a third-party SQLite storage adapter is sufficient for the foundation.

The access control pattern in aiogram 3 is a clean fit: a `BaseMiddleware` on the outer layer intercepts every incoming event, checks the user ID against the database whitelist, and either passes the event through or sends a rejection message and returns. This prevents any handler from ever running for an unknown user. The admin ID is read from environment config at startup.

Database setup is intentionally simple for this phase: two tables (`users` for whitelist + usage stats, no FK dependencies) created on startup with `CREATE TABLE IF NOT EXISTS`. All database I/O is async via aiosqlite. FSM state for conversation continuity uses `aiogram-fsm-sqlitestorage` (released Feb 2025, aiogram 3 compatible) instead of the default in-memory storage.

**Primary recommendation:** Use aiogram 3 `BaseMiddleware` (outer scope) for whitelist enforcement + aiosqlite for the whitelist/stats table + `aiogram-fsm-sqlitestorage` for FSM persistence. Bootstrap everything in `main()` with `asyncio.run()`.

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| aiogram | 3.25.0 | Telegram Bot API framework | Project decision; async-native, best-in-class for Python Telegram bots |
| aiosqlite | 0.20+ | Async SQLite access for whitelist/stats | Project decision; asyncio-native, no thread blocking |
| aiogram-fsm-sqlitestorage | 1.0.0 | Persistent FSM storage in SQLite | Released Feb 2025; keeps FSM state across restarts without Redis in Phase 1 |
| python-dotenv | 1.0+ | Load `.env` for bot token, admin ID | Standard pattern for secrets management in Python bots |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pydantic-settings | 2.x | Typed config from env | Use if config grows beyond 3-4 env vars |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| aiogram-fsm-sqlitestorage | RedisStorage (built-in) | Redis is more robust but requires running a Redis process; SQLite is zero-infra for Phase 1 |
| aiogram-fsm-sqlitestorage | aiogram-sqlite-storage (1.0.1, Sep 2023) | Last commit 2023; aiogram-fsm-sqlitestorage is newer (Feb 2025), prefer it |
| python-dotenv | os.environ directly | dotenv is safer and conventional; prevents committing secrets |

**Installation:**
```bash
pip install aiogram==3.25.0 aiosqlite aiogram-fsm-sqlitestorage python-dotenv
```

## Architecture Patterns

### Recommended Project Structure
```
bot/
├── main.py              # Entry point: creates Bot, Dispatcher, starts polling
├── config.py            # Reads env vars (BOT_TOKEN, ADMIN_ID, DB_PATH)
├── database.py          # aiosqlite: init_db(), get_whitelist(), add_user(), get_stats()
├── middlewares/
│   └── auth.py          # WhitelistMiddleware: blocks non-whitelisted users
├── handlers/
│   ├── admin.py         # /adduser, /stats commands (admin only)
│   └── common.py        # /start handler
└── .env                 # BOT_TOKEN, ADMIN_ID (never committed)
```

### Pattern 1: Outer Middleware for Whitelist Enforcement
**What:** A `BaseMiddleware` registered on `dp.update.outer_middleware()` checks every incoming update before any handler or filter runs. Non-whitelisted users get a rejection message and the middleware returns without calling the handler.
**When to use:** Any time you need to gate ALL bot interactions at the entry point.
**Example:**
```python
# Source: https://docs.aiogram.dev/en/latest/dispatcher/middlewares.html
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update
from typing import Callable, Any, Awaitable

class WhitelistMiddleware(BaseMiddleware):
    def __init__(self, db):
        self.db = db

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,  # This is an Update object at outer scope
        data: dict[str, Any],
    ) -> Any:
        # Extract user from the update
        user = data.get("event_from_user")
        if user is None:
            return  # Non-user events (e.g. channel posts): drop silently

        allowed = await self.db.is_whitelisted(user.id)
        if not allowed:
            # Send rejection — must use bot from data dict
            bot = data["bot"]
            chat_id = data.get("event_chat")
            if chat_id:
                await bot.send_message(chat_id.id, "Access denied.")
            return  # Do NOT call handler — stops pipeline

        return await handler(event, data)
```

### Pattern 2: Admin-Only Command Guard
**What:** Check that the sender is the configured admin ID before processing `/adduser` or `/stats`.
**When to use:** Commands that modify whitelist or expose private data.
**Example:**
```python
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

admin_router = Router()

@admin_router.message(Command("adduser"))
async def cmd_adduser(message: Message, config, db):
    if message.from_user.id != config.admin_id:
        await message.answer("Not authorized.")
        return
    # parse user ID from message text, add to DB
    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /adduser <user_id>")
        return
    await db.add_user(int(parts[1]))
    await message.answer(f"User {parts[1]} added.")
```

### Pattern 3: Database Initialization on Startup
**What:** Create tables idempotently when the bot starts, before polling begins.
**When to use:** Every startup — ensures schema exists without wiping data.
**Example:**
```python
# Source: https://aiosqlite.omnilib.dev/en/stable/
import aiosqlite

async def init_db(db_path: str):
    async with aiosqlite.connect(db_path) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                added_at TEXT DEFAULT (datetime('now')),
                cvs_generated INTEGER DEFAULT 0
            )
        """)
        await db.commit()
```

### Pattern 4: Wiring Everything in main()
**What:** Single async `main()` function creates Bot, Dispatcher with storage, registers middleware and routers, then starts polling.
**Example:**
```python
import asyncio
from aiogram import Bot, Dispatcher
from aiogram_fsm_sqlitestorage import SQLiteStorage

async def main():
    config = load_config()  # reads .env
    await init_db(config.db_path)
    db = Database(config.db_path)

    bot = Bot(token=config.bot_token)
    storage = SQLiteStorage(config.db_path)  # FSM state in same or separate DB
    dp = Dispatcher(storage=storage)

    dp.update.outer_middleware(WhitelistMiddleware(db))
    dp.include_router(common_router)
    dp.include_router(admin_router)

    await dp.start_polling(bot, config=config, db=db)

if __name__ == "__main__":
    asyncio.run(main())
```

### Anti-Patterns to Avoid
- **MemoryStorage for FSM:** State is lost on restart; use `aiogram-fsm-sqlitestorage` from day one.
- **Inner middleware for auth:** If you register on `dp.message.middleware()` instead of `dp.update.outer_middleware()`, callback queries and other event types bypass the guard.
- **Hardcoding admin IDs in code:** Read from `.env`; avoids committing sensitive data and allows changing without code edits.
- **Opening a new aiosqlite connection per query:** Open a persistent connection at startup and keep it open (or use a connection pool pattern); per-query `async with connect()` is fine for low volume but adds overhead.
- **Storing whitelist only in memory:** Always persist to SQLite so `/adduser` additions survive restarts.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| FSM persistence | Custom SQLite state serialization | `aiogram-fsm-sqlitestorage` | Handles all BaseStorage abstract methods correctly; serialization edge cases already solved |
| Env config loading | Manual `os.environ.get()` chains | `python-dotenv` + `os.environ` or `pydantic-settings` | Prevents key typos, handles .env parsing, keeps secrets out of code |
| Telegram API error handling | Custom retry loops | aiogram's built-in session with `aiohttp` | aiogram handles rate limits, network errors, and Telegram-specific error codes |

**Key insight:** The aiogram middleware system already solves access control cleanly. The only custom code needed is the whitelist lookup in your DB — don't reinvent the gating logic.

## Common Pitfalls

### Pitfall 1: Middleware Scope Confusion
**What goes wrong:** Registering middleware on `dp.message` means callback queries, inline queries, and other update types bypass the whitelist check entirely.
**Why it happens:** aiogram 3 has per-event-type middleware registrations; `dp.message.middleware()` only covers Message events.
**How to avoid:** Always register security middleware on `dp.update.outer_middleware()` — this covers ALL update types.
**Warning signs:** Testing only with text messages; bot accepts commands from unauthorized users via inline keyboards.

### Pitfall 2: `event_from_user` Is None for Some Updates
**What goes wrong:** Accessing `data["event_from_user"].id` raises `AttributeError` for channel posts or certain system messages that have no user.
**Why it happens:** Not all Telegram updates have a `from` field.
**How to avoid:** Always guard with `if user is None: return` before checking the whitelist.
**Warning signs:** Bot crashes on the first channel-forwarded message.

### Pitfall 3: Admin ID Type Mismatch
**What goes wrong:** Config loads `ADMIN_ID` as a string; comparison with `message.from_user.id` (int) always fails silently.
**Why it happens:** `os.environ` returns strings; Telegram user IDs are integers.
**How to avoid:** Cast `ADMIN_ID` to `int` when loading config: `admin_id = int(os.environ["ADMIN_ID"])`.
**Warning signs:** Admin commands do nothing; no error is raised.

### Pitfall 4: SQLite Write Contention
**What goes wrong:** Multiple concurrent updates try to write to SQLite simultaneously, causing `database is locked` errors.
**Why it happens:** SQLite allows only one writer at a time; aiogram processes updates concurrently by default.
**How to avoid:** Use WAL mode (`PRAGMA journal_mode=WAL`) after opening the DB connection; this allows concurrent reads and reduces lock contention.
**Warning signs:** Intermittent `OperationalError: database is locked` in logs under load.

### Pitfall 5: Bot Token in Source Code
**What goes wrong:** Token committed to git; bot can be taken over by anyone who finds it.
**Why it happens:** Convenience during development.
**How to avoid:** Always load token from `.env` via `python-dotenv`; add `.env` to `.gitignore` on day one.
**Warning signs:** Token appears in any `.py` file or commit history.

## Code Examples

Verified patterns from official sources:

### Registering Outer Middleware
```python
# Source: https://docs.aiogram.dev/en/latest/dispatcher/middlewares.html
dp.update.outer_middleware(WhitelistMiddleware(db))
```

### SQLite WAL Mode Setup
```python
# Source: https://aiosqlite.omnilib.dev/en/stable/
async with aiosqlite.connect(db_path) as db:
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA synchronous=NORMAL")
    await db.commit()
```

### FSM SQLite Storage Initialization
```python
# Source: https://pypi.org/project/aiogram-fsm-sqlitestorage/ (released Feb 2025)
from aiogram_fsm_sqlitestorage import SQLiteStorage
storage = SQLiteStorage("fsm_state.db")
dp = Dispatcher(storage=storage)
```

### Passing DB and Config into Handlers via Dispatcher
```python
# Source: aiogram 3 docs - workflow_data
await dp.start_polling(bot, config=config, db=db)
# In handlers, receive via keyword args:
async def cmd_start(message: Message, db, config): ...
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| aiogram 2.x `executor.start_polling()` | `asyncio.run(main())` + `dp.start_polling()` | aiogram 3.0 (2023) | Simpler async lifecycle; no executor object |
| Global bot object | `Bot` passed via `data` dict in middleware | aiogram 3.0 | Bot is injectable; no global state |
| Middleware as `@dp.middleware_handler` | `BaseMiddleware` class with `__call__` | aiogram 3.0 | Proper class-based, context-manager capable |
| `dp.register_message_handler()` | `@router.message(Filter())` decorators | aiogram 3.0 | Routers enable modular file organization |

**Deprecated/outdated:**
- `aiogram 2.x` patterns: All executor, middleware, and handler registration APIs changed in 3.x; any tutorial from before 2023 is likely wrong.
- `MemoryStorage`: Official docs warn against production use; use `aiogram-fsm-sqlitestorage` for Phase 1.

## Open Questions

1. **Which SQLite file(s) to use: one shared file or separate files for FSM state and app data?**
   - What we know: `aiogram-fsm-sqlitestorage` creates its own tables; aiosqlite app tables can be in the same file.
   - What's unclear: Whether table name conflicts exist if both use the same file.
   - Recommendation: Use two separate files (`app.db` and `fsm.db`) to avoid any schema collision; trivial cost.

2. **Does `aiogram-fsm-sqlitestorage` support WAL mode internally?**
   - What we know: Package is v1.0.0, released Feb 2025; source not deeply inspected.
   - What's unclear: Whether it sets WAL mode by default.
   - Recommendation: Set WAL mode on the app database explicitly; for the FSM database, accept default or set WAL separately after storage init.

## Sources

### Primary (HIGH confidence)
- https://docs.aiogram.dev/en/latest/dispatcher/middlewares.html — BaseMiddleware class, outer vs inner scope, call signature
- https://docs.aiogram.dev/en/latest/dispatcher/finite_state_machine/storages.html — Storage options; MemoryStorage not for production; RedisStorage and custom storage patterns
- https://aiosqlite.omnilib.dev/en/stable/ — aiosqlite API, context manager pattern, WAL mode
- https://pypi.org/project/aiogram/ — aiogram 3.25.0 confirmed latest stable (released Feb 10, 2026)

### Secondary (MEDIUM confidence)
- https://pypi.org/project/aiogram-fsm-sqlitestorage/ — v1.0.0, released Feb 15, 2025; aiogram 3 compatible; replaces MemoryStorage
- https://github.com/sashaferrum/aiogram_sqlite_storage — Alternative SQLite storage (v1.0.1, Sep 2023); less recent than aiogram-fsm-sqlitestorage
- https://docs.aiogram.dev/en/latest/migration_2_to_3.html — Confirms all 2.x patterns are deprecated

### Tertiary (LOW confidence)
- None — no unverified claims in this research

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — aiogram 3.25.0 confirmed on PyPI; aiosqlite confirmed on official docs; aiogram-fsm-sqlitestorage confirmed on PyPI
- Architecture: HIGH — Middleware pattern verified on official aiogram 3 docs
- Pitfalls: MEDIUM — Middleware scope pitfall verified by official docs; WAL mode and type mismatch from official SQLite/Python docs; admin ID type from general Python knowledge

**Research date:** 2026-02-26
**Valid until:** 2026-03-28 (aiogram moves fast; re-verify version before installing)
