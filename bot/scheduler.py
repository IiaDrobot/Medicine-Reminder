import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime

from db import list_all_reminders
from keyboards import taken_kb

def multi_text(uk: str, de: str, en: str) -> str:
    return (
        f"🇺🇦 {uk}\n\n"
        f"🇩🇪 {de}\n\n"
        f"🇬🇧 {en}"
    )

async def send_reminder(bot, user_id: int, rid: int, medicine: str, time: str):
    await bot.send_message(
        chat_id=user_id,
        text=multi_text(
            f"💊 Пора прийняти: {medicine} ⏰ {time}",
            f"💊 Zeit, einzunehmen: {medicine} ⏰ {time}",
            f"💊 Time to take: {medicine} ⏰ {time}"
        ),
        reply_markup=taken_kb(rid)
    )

def setup_scheduler(bot, default_tz: str):
    scheduler = AsyncIOScheduler(timezone=default_tz)

    @scheduler.scheduled_job("interval", minutes=1)
    async def check_reminders():
        rows = list_all_reminders()

        now = datetime.now(pytz.timezone(default_tz))
        current_time = now.strftime("%H:%M")

        for rid, user_id, med, time, tz, active in rows:
            if not active:
                continue

            try:
                user_tz = pytz.timezone(tz)
            except Exception:
                user_tz = pytz.timezone(default_tz)

            now_local = datetime.now(user_tz).strftime("%H:%M")

            if now_local == time:
                await send_reminder(bot, user_id, rid, med, time)

    scheduler.start()
    return scheduler
