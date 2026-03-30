from __future__ import annotations

import asyncio
import datetime as dt

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from config import load_config
from database import Database
from keyboards import ChecklistCb, DeleteTaskCb, build_checklist_kb, build_delete_tasks_kb
from scheduler import setup_scheduler


router = Router()


def _fire_for_streak(days: int) -> str:
    if days <= 0:
        return ""
    if days >= 30:
        return "🔥🔥🔥"
    if days >= 7:
        return "🔥🔥"
    return "🔥"


def _streak_title(days: int) -> str:
    fire = _fire_for_streak(days)
    if days <= 0:
        return "Стрик: <b>0</b>"
    return f"Стрик: <b>{days}</b> {fire}"


async def _render_checklist(db: Database, user_id: int, date: dt.date) -> tuple[str, object | None]:
    tasks = await db.list_tasks(user_id)
    if not tasks:
        text = (
            "У тебя пока нет задач.\n\n"
            "Добавь первую командой:\n"
            "<code>/addtask Выпить воды</code>"
        )
        return text, None

    cur_streak, _, _ = await db.get_streak(user_id)
    rows: list[tuple[int, str, bool]] = []
    done = 0
    for t in tasks:
        is_done = await db.is_task_completed(user_id, t.id, date)
        if is_done:
            done += 1
        rows.append((t.id, t.name, is_done))

    total = len(tasks)
    header = (
        f"📋 <b>Чеклист на сегодня</b>\n"
        f"{_streak_title(cur_streak)}\n"
        f"<b>Прогресс:</b> {done}/{total}\n\n"
        "Нажимай, чтобы отмечать:"
    )
    kb = build_checklist_kb(rows)
    return header, kb


@router.message(Command("start"))
async def cmd_start(message: Message, db: Database) -> None:
    user_id = message.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())
    cur, best, _ = await db.get_streak(user_id)
    text = (
        "Привет! Это твой личный бот-чеклист со стриком.\n\n"
        f"{_streak_title(cur)}\n"
        f"Лучший: <b>{best}</b>\n\n"
        "Команды:\n"
        "— /checklist — чеклист на сегодня\n"
        "— /addtask <i>текст</i> — добавить задачу\n"
        "— /deltask — удалить задачу\n"
        "— /tasks — список задач\n"
        "— /streak — статистика стрика"
    )
    await message.answer(text)


@router.message(Command("checklist"))
async def cmd_checklist(message: Message, db: Database) -> None:
    user_id = message.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())
    text, kb = await _render_checklist(db, user_id, dt.date.today())
    await message.answer(text, reply_markup=kb)


@router.message(Command("tasks"))
async def cmd_tasks(message: Message, db: Database) -> None:
    user_id = message.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())
    tasks = await db.list_tasks(user_id)
    if not tasks:
        await message.answer(
            "Задач пока нет. Добавь первую:\n<code>/addtask Сделать зарядку</code>"
        )
        return
    lines = ["🧩 <b>Твои задачи:</b>"]
    for i, t in enumerate(tasks, start=1):
        lines.append(f"{i}. {t.name}")
    await message.answer("\n".join(lines))


@router.message(Command("addtask"))
async def cmd_addtask(message: Message, db: Database) -> None:
    user_id = message.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())

    raw = (message.text or "").strip()
    parts = raw.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Использование: <code>/addtask Название задачи</code>")
        return

    payload = parts[1].strip()
    lines = [ln.strip() for ln in payload.splitlines() if ln.strip()]
    if not lines:
        await message.answer("Название задачи не может быть пустым.")
        return

    # Если прислали много строк — добавляем каждую как отдельную задачу.
    # Если одна строка — добавляем её.
    added: list[str] = []
    for ln in lines:
        name = " ".join(ln.split())  # убираем лишние пробелы/таб/переносы
        if not name:
            continue
        try:
            await db.add_task(user_id, name)
            added.append(name)
        except ValueError:
            continue

    if not added:
        await message.answer("Не получилось добавить задачи. Проверь текст.")
        return

    if len(added) == 1:
        await message.answer(f"Добавлено: <b>{added[0]}</b>\nОткрой /checklist.")
    else:
        preview = "\n".join([f"— {x}" for x in added[:20]])
        more = "" if len(added) <= 20 else f"\n…и ещё <b>{len(added) - 20}</b>"
        await message.answer(
            f"Добавлено задач: <b>{len(added)}</b>\n{preview}{more}\n\nОткрой /checklist."
        )


@router.message(Command("deltask"))
async def cmd_deltask(message: Message, db: Database) -> None:
    user_id = message.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())

    tasks = await db.list_tasks(user_id)
    if not tasks:
        await message.answer("Удалять нечего — задач пока нет.")
        return

    kb = build_delete_tasks_kb([(t.id, t.name) for t in tasks])
    await message.answer("Выбери задачу для удаления:", reply_markup=kb)


@router.message(Command("streak"))
async def cmd_streak(message: Message, db: Database) -> None:
    user_id = message.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())
    cur, best, last = await db.get_streak(user_id)
    last_txt = last if last else "—"
    await message.answer(
        "📈 <b>Статистика</b>\n"
        f"{_streak_title(cur)}\n"
        f"Лучший: <b>{best}</b>\n"
        f"Последний засчитанный день: <b>{last_txt}</b>"
    )


@router.callback_query(F.data.startswith(ChecklistCb.prefix + ":"))
async def cb_toggle_task(call: CallbackQuery, db: Database) -> None:
    user_id = call.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())

    parsed = ChecklistCb.try_parse(call.data or "")
    if parsed is None:
        await call.answer("Не понял кнопку.", show_alert=False)
        return

    today = dt.date.today()
    currently = await db.is_task_completed(user_id, parsed.task_id, today)
    await db.set_task_completed(user_id, parsed.task_id, today, completed=not currently)

    text, kb = await _render_checklist(db, user_id, today)
    try:
        await call.message.edit_text(text, reply_markup=kb)
    except Exception:
        # Например, если сообщение удалено/устарело — просто отправим новое
        await call.message.answer(text, reply_markup=kb)

    # Если после нажатия закрыли все задачи — подскажем, что день будет засчитан в 23:59
    done, total = await db.count_completed_for_date(user_id, today)
    if total > 0 and done == total:
        await call.answer("Класс! Все задачи на сегодня закрыты ✅\nЗачтём стрик в 23:59.", show_alert=True)
    else:
        await call.answer("Готово.")


@router.callback_query(F.data.startswith(DeleteTaskCb.prefix + ":"))
async def cb_delete_task(call: CallbackQuery, db: Database) -> None:
    user_id = call.from_user.id
    await db.ensure_user(user_id)
    await db.touch_activity(user_id, dt.date.today())

    parsed = DeleteTaskCb.try_parse(call.data or "")
    if parsed is None:
        await call.answer("Не понял кнопку.", show_alert=False)
        return

    ok = await db.delete_task(user_id, parsed.task_id)
    if not ok:
        await call.answer("Уже удалено.", show_alert=False)
        return

    tasks = await db.list_tasks(user_id)
    if not tasks:
        await call.message.edit_text("Готово. Задач больше нет.")
        await call.answer("Удалено.")
        return

    kb = build_delete_tasks_kb([(t.id, t.name) for t in tasks])
    await call.message.edit_text("Выбери задачу для удаления:", reply_markup=kb)
    await call.answer("Удалено.")


async def main() -> None:
    cfg = load_config()
    db = Database(cfg.db_path)
    await db.init()

    bot = Bot(token=cfg.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    dp.include_router(router)

    # dependency injection через middleware данных
    @dp.update.outer_middleware()
    async def db_middleware(handler, event, data):
        data["db"] = db
        return await handler(event, data)

    scheduler = setup_scheduler(bot=bot, db=db, tz=cfg.tz)
    scheduler.start()

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

