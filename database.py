from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Iterable

import aiosqlite


@dataclass(frozen=True)
class Task:
    id: int
    user_id: int
    name: str
    created_at: str


def _date_str(d: dt.date) -> str:
    return d.isoformat()


class Database:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path

    async def init(self) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL;")
            await db.execute("PRAGMA foreign_keys=ON;")

            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS users(
                    user_id INTEGER PRIMARY KEY
                );
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS user_state(
                    user_id INTEGER PRIMARY KEY,
                    last_activity_date TEXT,
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS completions(
                    user_id INTEGER NOT NULL,
                    task_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    PRIMARY KEY(user_id, task_id, date),
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
                );
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS streaks(
                    user_id INTEGER PRIMARY KEY,
                    current_streak INTEGER NOT NULL DEFAULT 0,
                    best_streak INTEGER NOT NULL DEFAULT 0,
                    last_completed_date TEXT,
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                """
            )

            await db.commit()

    async def ensure_user(self, user_id: int) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA foreign_keys=ON;")
            await db.execute("INSERT OR IGNORE INTO users(user_id) VALUES (?)", (user_id,))
            await db.execute("INSERT OR IGNORE INTO streaks(user_id) VALUES (?)", (user_id,))
            await db.execute("INSERT OR IGNORE INTO user_state(user_id) VALUES (?)", (user_id,))
            await db.commit()

    async def touch_activity(self, user_id: int, date: dt.date) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA foreign_keys=ON;")
            await db.execute(
                "INSERT INTO user_state(user_id, last_activity_date) VALUES (?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET last_activity_date=excluded.last_activity_date",
                (user_id, _date_str(date)),
            )
            await db.commit()

    async def get_last_activity_date(self, user_id: int) -> str | None:
        async with aiosqlite.connect(self._db_path) as db:
            cur = await db.execute(
                "SELECT last_activity_date FROM user_state WHERE user_id=?",
                (user_id,),
            )
            row = await cur.fetchone()
            return None if row is None else row[0]

    async def get_all_user_ids(self) -> list[int]:
        async with aiosqlite.connect(self._db_path) as db:
            cur = await db.execute("SELECT user_id FROM users")
            rows = await cur.fetchall()
            return [int(r[0]) for r in rows]

    async def add_task(self, user_id: int, name: str) -> int:
        name = name.strip()
        if not name:
            raise ValueError("Пустое имя задачи")
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA foreign_keys=ON;")
            cur = await db.execute(
                "INSERT INTO tasks(user_id, name) VALUES (?, ?)",
                (user_id, name),
            )
            await db.commit()
            return int(cur.lastrowid)

    async def list_tasks(self, user_id: int) -> list[Task]:
        async with aiosqlite.connect(self._db_path) as db:
            cur = await db.execute(
                "SELECT id, user_id, name, created_at FROM tasks WHERE user_id=? ORDER BY id",
                (user_id,),
            )
            rows = await cur.fetchall()
            return [Task(id=r[0], user_id=r[1], name=r[2], created_at=r[3]) for r in rows]

    async def delete_task(self, user_id: int, task_id: int) -> bool:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA foreign_keys=ON;")
            cur = await db.execute(
                "DELETE FROM tasks WHERE user_id=? AND id=?",
                (user_id, task_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def is_task_completed(self, user_id: int, task_id: int, date: dt.date) -> bool:
        async with aiosqlite.connect(self._db_path) as db:
            cur = await db.execute(
                "SELECT 1 FROM completions WHERE user_id=? AND task_id=? AND date=? LIMIT 1",
                (user_id, task_id, _date_str(date)),
            )
            row = await cur.fetchone()
            return row is not None

    async def set_task_completed(self, user_id: int, task_id: int, date: dt.date, completed: bool) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA foreign_keys=ON;")
            if completed:
                await db.execute(
                    "INSERT OR IGNORE INTO completions(user_id, task_id, date) VALUES (?, ?, ?)",
                    (user_id, task_id, _date_str(date)),
                )
            else:
                await db.execute(
                    "DELETE FROM completions WHERE user_id=? AND task_id=? AND date=?",
                    (user_id, task_id, _date_str(date)),
                )
            await db.commit()

    async def count_completed_for_date(self, user_id: int, date: dt.date) -> tuple[int, int]:
        async with aiosqlite.connect(self._db_path) as db:
            cur_total = await db.execute("SELECT COUNT(*) FROM tasks WHERE user_id=?", (user_id,))
            total = int((await cur_total.fetchone())[0])

            cur_done = await db.execute(
                """
                SELECT COUNT(*)
                FROM completions c
                JOIN tasks t ON t.id=c.task_id
                WHERE c.user_id=? AND c.date=? AND t.user_id=?
                """,
                (user_id, _date_str(date), user_id),
            )
            done = int((await cur_done.fetchone())[0])
            return done, total

    async def get_streak(self, user_id: int) -> tuple[int, int, str | None]:
        async with aiosqlite.connect(self._db_path) as db:
            cur = await db.execute(
                "SELECT current_streak, best_streak, last_completed_date FROM streaks WHERE user_id=?",
                (user_id,),
            )
            row = await cur.fetchone()
            if row is None:
                return 0, 0, None
            return int(row[0]), int(row[1]), row[2]

    async def reset_streak(self, user_id: int) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                "UPDATE streaks SET current_streak=0 WHERE user_id=?",
                (user_id,),
            )
            await db.commit()

    async def apply_daily_result(self, user_id: int, date: dt.date, all_done: bool) -> tuple[int, int]:
        """
        Применяет результат дня.
        Возвращает (current_streak, best_streak) после применения.
        Защита от двойного начисления: если last_completed_date == date и all_done, повторно не инкрементим.
        """
        date_s = _date_str(date)
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA foreign_keys=ON;")
            cur = await db.execute(
                "SELECT current_streak, best_streak, last_completed_date FROM streaks WHERE user_id=?",
                (user_id,),
            )
            row = await cur.fetchone()
            if row is None:
                current, best, last = 0, 0, None
                await db.execute("INSERT OR IGNORE INTO streaks(user_id) VALUES (?)", (user_id,))
            else:
                current, best, last = int(row[0]), int(row[1]), row[2]

            if all_done:
                if last != date_s:
                    current += 1
                    if current > best:
                        best = current
                    last = date_s
                    await db.execute(
                        "UPDATE streaks SET current_streak=?, best_streak=?, last_completed_date=? WHERE user_id=?",
                        (current, best, last, user_id),
                    )
            else:
                current = 0
                await db.execute(
                    "UPDATE streaks SET current_streak=? WHERE user_id=?",
                    (current, user_id),
                )

            await db.commit()
            return current, best

    async def bulk_delete_tasks(self, user_id: int, task_ids: Iterable[int]) -> int:
        ids = [int(x) for x in task_ids]
        if not ids:
            return 0
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("PRAGMA foreign_keys=ON;")
            placeholders = ",".join(["?"] * len(ids))
            cur = await db.execute(
                f"DELETE FROM tasks WHERE user_id=? AND id IN ({placeholders})",
                (user_id, *ids),
            )
            await db.commit()
            return int(cur.rowcount)

