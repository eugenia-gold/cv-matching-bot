import os
import aiosqlite


async def init_db(db_path: str) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA synchronous=NORMAL")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id       INTEGER PRIMARY KEY,
                added_at      TEXT    DEFAULT (datetime('now')),
                cvs_generated INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_cvs (
                user_id     INTEGER PRIMARY KEY REFERENCES users(user_id),
                cv_text     TEXT    NOT NULL,
                uploaded_at TEXT    DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_jobs (
                user_id  INTEGER PRIMARY KEY REFERENCES users(user_id),
                job_text TEXT    NOT NULL,
                job_url  TEXT,
                saved_at TEXT    DEFAULT (datetime('now'))
            )
        """)
        await db.commit()


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._db = await aiosqlite.connect(self.db_path)
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA synchronous=NORMAL")
        await self._db.commit()

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    async def is_whitelisted(self, user_id: int) -> bool:
        async with self._db.execute(
            "SELECT 1 FROM users WHERE user_id = ?", (user_id,)
        ) as cursor:
            return await cursor.fetchone() is not None

    async def add_user(self, user_id: int) -> None:
        await self._db.execute(
            "INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,)
        )
        await self._db.commit()

    async def increment_cvs_generated(self, user_id: int) -> None:
        await self._db.execute(
            "UPDATE users SET cvs_generated = cvs_generated + 1 WHERE user_id = ?",
            (user_id,),
        )
        await self._db.commit()

    async def save_cv_text(self, user_id: int, cv_text: str) -> None:
        """Insert or replace CV text for user. Handles both CVM-01 and CVM-02."""
        await self._db.execute(
            """
            INSERT INTO user_cvs (user_id, cv_text, uploaded_at)
            VALUES (?, ?, datetime('now'))
            ON CONFLICT(user_id) DO UPDATE SET
                cv_text = excluded.cv_text,
                uploaded_at = excluded.uploaded_at
            """,
            (user_id, cv_text),
        )
        await self._db.commit()

    async def get_cv_text(self, user_id: int) -> str | None:
        """Retrieve stored CV text for user, or None if not uploaded."""
        async with self._db.execute(
            "SELECT cv_text FROM user_cvs WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
        return row[0] if row else None

    async def has_cv(self, user_id: int) -> bool:
        """Return True if user has a stored CV."""
        async with self._db.execute(
            "SELECT 1 FROM user_cvs WHERE user_id = ?", (user_id,)
        ) as cursor:
            return await cursor.fetchone() is not None

    async def save_job_text(self, user_id: int, job_text: str, job_url: str | None = None) -> None:
        """Insert or replace job text for user."""
        await self._db.execute(
            """
            INSERT INTO user_jobs (user_id, job_text, job_url, saved_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(user_id) DO UPDATE SET
                job_text = excluded.job_text,
                job_url = excluded.job_url,
                saved_at = excluded.saved_at
            """,
            (user_id, job_text, job_url),
        )
        await self._db.commit()

    async def get_job_text(self, user_id: int) -> str | None:
        """Retrieve stored job text for user, or None if not saved."""
        async with self._db.execute(
            "SELECT job_text FROM user_jobs WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
        return row[0] if row else None

    async def get_stats(self) -> list[dict]:
        async with self._db.execute(
            "SELECT user_id, added_at, cvs_generated FROM users ORDER BY added_at"
        ) as cursor:
            rows = await cursor.fetchall()
        return [
            {"user_id": r[0], "added_at": r[1], "cvs_generated": r[2]}
            for r in rows
        ]
