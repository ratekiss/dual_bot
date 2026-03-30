from __future__ import annotations

import datetime as dt

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from database import Database


def _fire_for_streak(days: int) -> str:
    if days <= 0:
        return ""
    if days >= 30:
        return "🔥🔥🔥"
    if days >= 7:
        return "🔥🔥"
    return "🔥"


async def _daily_check(bot: Bot, db: Database) -> None:
    # Проверяем "сегодня" (то есть день, который заканчивается в 23:59)
    today = dt.date.today()
    user_ids = await db.get_all_user_ids()
    for user_id in user_ids:
        done, total = await db.count_completed_for_date(user_id, today)
        if total <= 0:
            # Нет задач — ничего не сжигаем и не начисляем
            continue

        all_done = done == total
        current, best = await db.apply_daily_result(user_id, today, all_done=all_done)

        if all_done:
            fire = _fire_for_streak(current)
            await bot.send_message(
                user_id,
                "✅ <b>День закрыт!</b>\n"
                f"Все задачи выполнены: <b>{done}/{total}</b>\n"
                f"Стрик: <b>{current}</b> {fire}\n"
                f"Лучший: <b>{best}</b>",
            )
        else:
            await bot.send_message(
                user_id,
                "💥 <b>Стрик сгорел</b>\n"
                f"Выполнено: <b>{done}/{total}</b>\n"
                "Завтра начнём заново — держись!",
            )


async def _evening_reminder(bot: Bot, db: Database) -> None:
    today = dt.date.today()
    today_s = today.isoformat()
    user_ids = await db.get_all_user_ids()
    for user_id in user_ids:
        done, total = await db.count_completed_for_date(user_id, today)
        if total <= 0:
            continue
        last_activity = await db.get_last_activity_date(user_id)
        if done == total:
            continue

        if last_activity != today_s:
            await bot.send_message(
                user_id,
                "🔔 <b>Напоминание</b>\n"
                "Ты сегодня ещё не отмечался в чеклисте.\n"
                "Открой: /checklist",
            )
        else:
            await bot.send_message(
                user_id,
                "🔔 <b>Напоминание</b>\n"
                f"Сегодня выполнено: <b>{done}/{total}</b>\n"
                "Если хочешь сохранить стрик — закрой все задачи до 23:59.\n"
                "Открой: /checklist",
            )


async def _morning_reminder(bot: Bot, db: Database) -> None:
    today = dt.date.today()
    user_ids = await db.get_all_user_ids()
    for user_id in user_ids:
        done, total = await db.count_completed_for_date(user_id, today)
        if total <= 0:
            continue
        if done == total:
            continue

        await bot.send_message(
            user_id,
            "🌅 <b>Доброе утро!</b>\n"
            "Открой чеклист и начни день со стрика:\n"
            "/checklist",
        )


def setup_scheduler(bot: Bot, db: Database, tz: str) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=tz)
    trigger = CronTrigger(hour=23, minute=59)
    scheduler.add_job(_daily_check, trigger=trigger, args=[bot, db], id="daily_check", replace_existing=True)
    scheduler.add_job(
        _evening_reminder,
        trigger=CronTrigger(hour=20, minute=0),
        args=[bot, db],
        id="evening_reminder",
        replace_existing=True,
    )
    scheduler.add_job(
        _morning_reminder,
        trigger=CronTrigger(hour=9, minute=0),
        args=[bot, db],
        id="morning_reminder",
        replace_existing=True,
    )
    return scheduler

