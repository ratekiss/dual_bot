from __future__ import annotations

from dataclasses import dataclass

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


@dataclass(frozen=True)
class ChecklistCb:
    task_id: int

    prefix = "chk"

    def pack(self) -> str:
        return f"{self.prefix}:{self.task_id}"

    @classmethod
    def try_parse(cls, data: str) -> "ChecklistCb | None":
        if not data or not data.startswith(cls.prefix + ":"):
            return None
        try:
            _, raw = data.split(":", 1)
            return cls(task_id=int(raw))
        except Exception:
            return None


@dataclass(frozen=True)
class DeleteTaskCb:
    task_id: int

    prefix = "del"

    def pack(self) -> str:
        return f"{self.prefix}:{self.task_id}"

    @classmethod
    def try_parse(cls, data: str) -> "DeleteTaskCb | None":
        if not data or not data.startswith(cls.prefix + ":"):
            return None
        try:
            _, raw = data.split(":", 1)
            return cls(task_id=int(raw))
        except Exception:
            return None


def build_checklist_kb(task_rows: list[tuple[int, str, bool]]) -> InlineKeyboardMarkup:
    """
    task_rows: [(task_id, task_name, completed_today)]
    """
    kb = InlineKeyboardBuilder()
    for task_id, name, done in task_rows:
        status = "✅" if done else "❌"
        kb.row(
            InlineKeyboardButton(text=f"{status} {name}", callback_data=ChecklistCb(task_id=task_id).pack())
        )
    return kb.as_markup()


def build_delete_tasks_kb(tasks: list[tuple[int, str]]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for task_id, name in tasks:
        kb.row(
            InlineKeyboardButton(text=f"🗑 {name}", callback_data=DeleteTaskCb(task_id=task_id).pack())
        )
    return kb.as_markup()

