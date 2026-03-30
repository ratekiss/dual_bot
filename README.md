# Telegram streak checklist bot (aiogram 3)

Личный бот-чеклист со стриком в стиле Duolingo: каждый день закрываешь все задачи — стрик растёт 🔥. Пропустил — стрик сгорает и становится 0.

## Установка

Python: 3.11+

1) Создай и активируй виртуальное окружение.
2) Установи зависимости:

```bash
pip install -r requirements.txt
```

3) Создай `.env` (можно скопировать из `.env.example`) и укажи токен:

- `BOT_TOKEN` — токен бота из @BotFather
- `DB_PATH` — путь к SQLite файлу (по умолчанию `streakbot.sqlite3`)
- `TZ` — таймзона для ежедневной проверки (по умолчанию `Europe/Moscow`)

## Запуск

```bash
python bot.py
```

## Деплой на Railway через GitHub

1) Убедись, что `.env` не попадёт в репозиторий (уже добавлено в `.gitignore`).
2) Создай репозиторий и запушь проект:

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin <URL_твоего_репозитория>
git push -u origin main
```

3) Railway:
 - New Project → Deploy from GitHub Repo → выбери репозиторий
 - В Project → Variables добавь:
   - `BOT_TOKEN` (новый токен)
   - `DB_PATH=streakbot.sqlite3`
   - `TZ=Europe/Moscow`
 - Нажми Deploy (если не стартанул автоматически)

Railway возьмёт команду запуска из `railway.toml`: `python bot.py`.

## Команды

- `/start` — приветствие + текущий стрик
- `/checklist` — чеклист на сегодня с кнопками ✅/❌
- `/streak` — текущий/лучший стрик
- `/addtask <название>` — добавить задачу
- `/deltask` — удалить задачу кнопками
- `/tasks` — список задач

## Автопроверка (23:59)

APScheduler каждый день в 23:59 проверяет по каждому `user_id`:

- если выполнены все задачи за день → стрик +1
- если нет → стрик сбрасывается в 0

