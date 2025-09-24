import logging
import os
import re
import pytz
from datetime import datetime

from aiogram import Bot, Dispatcher, types
from aiogram.types import InputFile
from aiogram.utils import executor
from aiogram.dispatcher.filters import CommandStart, Command
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup

from config import BOT_TOKEN, DEFAULT_TZ
from db import (
    init_db, wait_for_db, add_reminder, list_reminders,
    delete_reminder_by_name, set_timezone, get_timezone,
    mark_taken, get_history, get_stats,
)
from scheduler import setup_scheduler
from keyboards import main_menu, taken_kb

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot, storage=MemoryStorage())


def multi_text(uk: str, de: str, en: str) -> str:
    """Сообщение с тремя переводами"""
    return f"🇺🇦 {uk}\n\n🇩🇪 {de}\n\n🇬🇧 {en}"


class AddReminderStates(StatesGroup):
    name = State()
    time = State()


class DeleteReminderStates(StatesGroup):
    name = State()


def detect_lang(msg: types.Message) -> str:
    """Определение языка пользователя"""
    code = (msg.from_user.language_code or "").lower()
    if code.startswith("uk"):
        return "ua"
    if code.startswith("de"):
        return "de"
    return "en"


# START
@dp.message_handler(CommandStart())
async def start(msg: types.Message):
    """Greeting with a picture and menu"""
    base_dir = os.path.dirname(__file__)
    photo_path = os.path.join(base_dir, "images", "meds.jpeg")
    photo = InputFile(photo_path)  # bot/images/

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


# HELP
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
    """Проверка формата времени HH:MM"""
    return re.match(r"^([01]\d|2[0-3]):[0-5]\d$", s) is not None


# FSM ADD
@dp.message_handler(lambda m: m.text and "/add" in m.text, state="*")
async def btn_add_start(msg: types.Message, state: FSMContext):
    await AddReminderStates.name.set()
    await msg.answer(multi_text("Введи назву препарату:", "Name eingeben:", "Enter medicine:"))


@dp.message_handler(state=AddReminderStates.name)
async def add_get_name(msg: types.Message, state: FSMContext):
    await state.update_data(name=msg.text.strip())
    await AddReminderStates.time.set()
    await msg.answer(multi_text("Вкажи час (HH:MM):", "Zeit angeben (HH:MM):", "Enter time (HH:MM):"))


@dp.message_handler(state=AddReminderStates.time)
async def add_get_time(msg: types.Message, state: FSMContext):
    time_text = msg.text.strip()
    if not valid_hhmm(time_text):
        await msg.answer(multi_text("⏰ Невірний формат.", "⏰ Falsches Format.", "⏰ Wrong format."))
        return

    data = await state.get_data()
    name = data["name"]
    add_reminder(msg.from_user.id, name, time_text, DEFAULT_TZ)
    await state.finish()

    await msg.answer(multi_text(
        f"✅ Додано: {name} о {time_text}.",
        f"✅ Hinzugefügt: {name} um {time_text}.",
        f"✅ Added: {name} at {time_text}."
    ))


# FSM DELETE
@dp.message_handler(lambda m: m.text and "/delete" in m.text, state="*")
async def btn_delete_start(msg: types.Message, state: FSMContext):
    await DeleteReminderStates.name.set()
    await msg.answer(multi_text("Введи назву:", "Name eingeben:", "Enter name:"))


@dp.message_handler(state=DeleteReminderStates.name)
async def delete_get_name(msg: types.Message, state: FSMContext):
    name = msg.text.strip()
    await state.finish()

    deleted = delete_reminder_by_name(msg.from_user.id, name)
    if deleted > 0:
        await msg.answer(multi_text("🗑 Видалено.", "🗑 Gelöscht.", "🗑 Deleted."))
    else:
        await msg.answer(multi_text("❌ Не знайдено.", "❌ Nicht gefunden.", "❌ Not found."))


# LIST
@dp.message_handler(Command("list"))
async def cmd_list(msg: types.Message):
    rows = list_reminders(msg.from_user.id)

    if not rows:
        await msg.answer(multi_text("⚠️ Немає нагадувань.", "⚠️ Keine Erinnerungen.", "⚠️ No reminders."))
        return

    lines = [
        f"{r[0]}. 💊 {r[1]} — ⏰ {r[2]} ({r[3]})"
        for r in rows
    ]
    await msg.answer("\n".join(lines))


# HISTORY
@dp.message_handler(Command("history"))
async def cmd_history(msg: types.Message):
    rows = get_history(msg.from_user.id, limit=10)

    if not rows:
        await msg.answer(multi_text("📭 Порожньо.", "📭 Leer.", "📭 Empty."))
        return

    tz = pytz.timezone(get_timezone(msg.from_user.id) or "UTC")
    lines = []

    for t, med in rows:
        uts_time = datetime.fromisoformat(str(t))
        if uts_time.tzinfo is None:
            uts_time = uts_time.replace(tzinfo=pytz.UTC)
        local_time = uts_time.astimezone(tz)
        lines.append(f"• {local_time.strftime('%Y-%m-%d %H:%M')} — 💊 {med}")

    await msg.answer("\n".join(lines))


# STATS
@dp.message_handler(Command("stats"))
async def cmd_stats(msg: types.Message):
    total, taken = get_stats(msg.from_user.id)
    await msg.answer(multi_text(
        f"📊 Всього: {total}, прийнято: {taken}",
        f"📊 Gesamt: {total}, eingenommen: {taken}",
        f"📊 Total: {total}, taken: {taken}"
    ))


# TIMEZONE
@dp.message_handler(Command("tz"))
async def cmd_tz(msg: types.Message):
    """Change time zone """
    parts = msg.text.split(maxsplit=1)
    if len(parts) < 2:
        await msg.reply(multi_text(
            "❌ Невірний формат.\nПриклади:\n/tz Europe/Kyiv\n/tz Europe/Berlin\n/tz Europe/London\n/tz UTC",
            "❌ Ungültiges Format.\nBeispiele:\n/tz Europe/Berlin\n/tz Europe/Kyiv\n/tz Europe/London\n/tz UTC",
            "❌ Invalid format.\nExamples:\n/tz Europe/Berlin\n/tz Europe/Kyiv\n/tz Europe/London\n/tz UTC"
        ))
        return

    tz = parts[1].strip()
    try:
        pytz.timezone(tz)
    except Exception:
        await msg.reply(multi_text(
            "❌ Невірний часовий пояс.\nПриклади:\nEurope/Kyiv, Europe/Berlin, Europe/London, UTC",
            "❌ Ungültige Zeitzone.\nBeispiele:\nEurope/Berlin, Europe/Kyiv, Europe/London, UTC",
            "❌ Invalid timezone.\nExamples:\nEurope/Berlin, Europe/Kyiv, Europe/London, UTC"
        ))
        return

    set_timezone(msg.from_user.id, tz)
    await msg.answer(multi_text(
        f"🌍 Часовий пояс оновлено: {tz}",
        f"🌍 Zeitzone aktualisiert: {tz}",
        f"🌍 Timezone updated: {tz}"
    ))


# button "Accepted"
@dp.callback_query_handler(lambda c: c.data.startswith("taken:"))
async def process_callback_taken(callback_query: types.CallbackQuery):
    rid = int(callback_query.data.split(":")[1])
    mark_taken(rid, datetime.utcnow().isoformat())

    await callback_query.message.edit_text(multi_text("✅ Прийнято.", "✅ Eingenommen.", "✅ Taken."))
    await callback_query.answer()


# text button handlers
@dp.message_handler(lambda m: m.text and "/list" in m.text)
async def btn_list(msg: types.Message):
    await cmd_list(msg)


@dp.message_handler(lambda m: m.text and "/history" in m.text)
async def btn_history(msg: types.Message):
    await cmd_history(msg)


@dp.message_handler(lambda m: m.text and "/stats" in m.text)
async def btn_stats(msg: types.Message):
    await cmd_stats(msg)


@dp.message_handler(lambda m: m.text and "/tz" in m.text)
async def btn_tz(msg: types.Message):
    await cmd_tz(msg)


if __name__ == "__main__":
    wait_for_db()
    init_db()
    setup_scheduler(bot, DEFAULT_TZ)
    executor.start_polling(dp, skip_updates=True)
