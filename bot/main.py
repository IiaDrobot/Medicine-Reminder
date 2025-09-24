import logging
import os
import re
import pytz
from datetime import datetime

from aiogram import Bot, Dispatcher, types
from aiogram.dispatcher.filters import CommandStart, Command
from aiogram.types import InputFile
from aiogram.utils import executor

from config import BOT_TOKEN, DEFAULT_TZ
from db import (
    init_db,
    wait_for_db,
    add_reminder,
    list_reminders,
    delete_reminder_by_name,
    set_timezone,
    get_timezone,
    mark_taken,
    get_history,
)
from scheduler import setup_scheduler
from keyboards import main_menu, taken_kb


# ======================== SETTING ========================
logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot)


# ======================== MULTILINGUAL MESSAGES ========================
def multi_text(uk: str, de: str, en: str) -> str:
    """Formats messages in 3 languages"""
    return (
        f"🇺🇦 {uk}\n\n"
        f"🇩🇪 {de}\n\n"
        f"🇬🇧 {en}"
    )


# ======================== COMMANDS ========================

@dp.message_handler(CommandStart())
async def start(msg: types.Message):
    """Greeting with a picture and menu"""
    base_dir = os.path.dirname(__file__)
    photo_path = os.path.join(base_dir, "images","meds.jpeg")
    photo = InputFile(photo_path)  #  bot/images/

    await bot.send_photo(
        chat_id=msg.chat.id,
        photo=photo,
        caption=multi_text(
            "👋 Привіт! Я бот-нагадувач.\nВикористовуй меню нижче або команди (/help для довідки)",
            "👋 Hallo! Ich bin dein Erinnerungs-Bot.\nBenutze das Menü unten oder Befehle (/help für Hilfe)",
            "👋 Hello! I'm your reminder bot.\nUse the menu below or commands (/help for help)"
        ),
        reply_markup=main_menu()
    )


@dp.message_handler(Command("help"))
async def cmd_help(msg: types.Message):
    """Command help"""
    await msg.answer(multi_text(
        "ℹ️ Допомога\n\n"
        "➕ /add Назва HH:MM — додати нагадування\n"
        "📋 /list — список нагадувань\n"
        "🗑 /delete Назва — видалити нагадування\n"
        "🌍 /tz Europe/Kyiv — змінити часовий пояс\n"
        "📜 /history — історія прийомів\n"
        "📊 /stats — статистика\n\n"
        "📩 Питання? Пиши сюди: @ijadrobot",

        "ℹ️ Hilfe\n\n"
        "➕ /add Name HH:MM — Erinnerung hinzufügen\n"
        "📋 /list — Erinnerungen anzeigen\n"
        "🗑 /delete Name — Erinnerung löschen\n"
        "🌍 /tz Europe/Berlin — Zeitzone ändern\n"
        "📜 /history — Verlauf anzeigen\n"
        "📊 /stats — Statistik\n\n"
        "📩 Fragen? Schreib an: @ijadrobot",


        "ℹ️ Help\n\n"
        "➕ /add Name HH:MM — add a reminder\n"
        "📋 /list — show reminders\n"
        "🗑 /delete Name — delete reminder\n"
        "🌍 /tz Europe/London — change timezone\n"
        "📜 /history — show history\n"
        "📊 /stats — statistics\n\n"
        "📩 Questions? Contact: @ijadrobot"
    ))


def valid_hhmm(s: str) -> bool:
    """Checking the time format"""
    return re.match(r"^([01]\d|2[0-3]):[0-5]\d$", s) is not None


@dp.message_handler(Command("add"))
async def cmd_add(msg: types.Message):
    """Add a reminder"""
    parts = msg.text.split(maxsplit=1)
    if len(parts) < 2 or " " not in parts[1]:
        await msg.reply(multi_text(
            "❌ Формат: /add Назва HH:MM",
            "❌ Format: /add Name HH:MM",
            "❌ Format: /add Name HH:MM"
        ))
        return

    name, time = parts[1].rsplit(" ", 1)
    if not valid_hhmm(time):
        await msg.reply(multi_text(
            "⏰ Час повинен бути у форматі HH:MM",
            "⏰ Zeit muss im Format HH:MM sein",
            "⏰ Time must be in HH:MM format"
        ))
        return

    rid = add_reminder(msg.from_user.id, name, time, DEFAULT_TZ)
    await msg.answer(multi_text(
        f"✅ Додано: 💊 {name} о {time}. ID: {rid}",
        f"✅ Hinzugefügt: 💊 {name} um {time}. ID: {rid}",
        f"✅ Added: 💊 {name} at {time}. ID: {rid}"
    ))


@dp.message_handler(Command("list"))
async def cmd_list(msg: types.Message):
    """Show the list of reminders"""
    rows = list_reminders(msg.from_user.id)
    if not rows:
        await msg.answer(multi_text(
            "⚠️ У тебе ще немає нагадувань.",
            "⚠️ Du hast noch keine Erinnerungen.",
            "⚠️ You have no reminders yet."
        ))
        return

    lines = [
        f"{r[0]}. 💊 {r[1]} — ⏰ {r[2]} ({r[3]}) "
        f"{'✅ активно' if r[4] else '❌ неактивно'} (uk)\n"
        f"{'✅ Aktiv' if r[4] else '❌ Inaktiv'} (de)\n"

        f"{'✅ Active' if r[4] else '❌ Inactive'} (en)"
        for r in rows
    ]
    await msg.answer("\n".join(lines))


@dp.message_handler(Command("delete"))
async def cmd_delete(msg: types.Message):
    """Delete reminder by name """
    parts = msg.text.split(maxsplit=1)
    if len(parts) < 2 :
        await msg.reply(multi_text(
            "❌ Формат: /delete ID",
            "❌ Format: /delete ID",
            "❌ Format: /delete ID"
        ))
        return
    name = parts[1].strip()
    deleted = delete_reminder_by_name(msg.from_user.id, name)

    if deleted > 0:
        await msg.answer(multi_text("🗑 Видалено.", "🗑 Gelöscht.", "🗑 Deleted."))
    else:
        await msg.answer(multi_text("❌ Не знайдено.", "❌ Nicht gefunden.", "❌ Not found."))


@dp.message_handler(Command("tz"))
async def cmd_tz(msg: types.Message):
    """Change time zone """
    parts = msg.text.split(maxsplit=1)
    if len(parts) < 2:
        await msg.reply(multi_text(
            "❌ Формат: /tz Europe/Kyiv",
            "❌ Format: /tz Europe/Berlin",
            "❌ Format: /tz Europe/London"
        ))
        return

    tz = parts[1].strip()
    try:
        pytz.timezone(tz)
    except Exception:
        await msg.reply(multi_text(
            "❌ Невірний часовий пояс.",
            "❌ Ungültige Zeitzone.",
            "❌ Invalid timezone."
        ))
        return

    set_timezone(msg.from_user.id, tz)
    await msg.answer(multi_text(
        f"🌍 Часовий пояс оновлено: {tz}",
        f"🌍 Zeitzone aktualisiert: {tz}",
        f"🌍 Timezone updated: {tz}"
    ))


@dp.message_handler(Command("history"))
async def cmd_history(msg: types.Message):
    """History of reminders"""
    rows = get_history(msg.from_user.id, limit=10)
    if not rows:
        await msg.answer(multi_text(
            "📭 Історія порожня.",
            "📭 Verlauf ist leer.",
            "📭 History is empty."
        ))
        return

   # lines = [f"• {t.replace('T', ' ')[:16]} — 💊 {med}" for (t, med) in rows]
   # await msg.answer("\n".join(lines))
    user_tz = get_timezone(msg.from_user.id) or "UTC"
   #print("DEBUG: user_tz =", user_tz)
    tz = pytz.timezone(user_tz)
    lines = []
    for t, med in rows:
        #uts_time = datetime.fromisoformat(t)
        #if uts_time.tzinfo is None:
        if isinstance(t, str):
            try:
                uts_time = datetime.fromisoformat(t)
            except ValueError:
                uts_time = datetime.strptime(t, "%Y-%m-%dT%H:%M:%S")
        else:
            uts_time = t
        if uts_time.tzinfo is None:
            uts_time = uts_time.replace(tzinfo=pytz.UTC)
        local_time = uts_time.astimezone(tz)
        lines.append(f"• {local_time.strftime('%Y-%m-%d %H:%M')} — 💊 {med}")
    await msg.answer("\n".join(lines))


@dp.message_handler(Command("stats"))
async def cmd_stats(msg: types.Message):
    """Show statistics"""
    from db import get_stats

    total, taken = get_stats(msg.from_user.id)

    await msg.answer(multi_text(
        uk=f"📊 Статистика:\nВсього нагадувань: {total}\nПрийнято: {taken}",
        de=f"📊 Statistik:\nGesamt Erinnerungen: {total}\nEingenommen: {taken}",
        en=f"📊 Statistics:\nTotal reminders: {total}\nTaken: {taken}"
    ))


# ======================== BUTTONS ========================

@dp.callback_query_handler(lambda c: c.data.startswith("taken:"))
async def process_callback_taken(callback_query: types.CallbackQuery):
    """Tick as usual"""
    rid = int(callback_query.data.split(":")[1])
    mark_taken(rid, datetime.utcnow().isoformat())

    await callback_query.message.edit_text(multi_text(
        "✅ Позначено як прийняте.",
        "✅ Als eingenommen markiert.",
        "✅ Marked as taken."
    ))
    await callback_query.answer()


# ======================== MAIN ========================

if __name__ == "__main__":
    wait_for_db()
    init_db()
    setup_scheduler(bot, DEFAULT_TZ)
    executor.start_polling(dp, skip_updates=True)
