from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

def main_menu() -> ReplyKeyboardMarkup:
    """Main menu with commands(buttons and commands)"""
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(
        KeyboardButton("➕ Додати (/add)"),
        KeyboardButton("📋 Список (/list)")
    )
    kb.row(
        KeyboardButton("🗑 Видалити (/delete)"),
        KeyboardButton("🌍 Часовий пояс (/tz)")
    )
    kb.row(
        KeyboardButton("📜 Історія (/history)"),
        KeyboardButton("📊 Статистика (/stats)")
    )
    return kb

def taken_kb(rid: int) -> InlineKeyboardMarkup:
    """Inline confirmation button"""
    kb = InlineKeyboardMarkup()
    kb.add(
        InlineKeyboardButton(
            text="✅ Прийняв / Eingenommen / Taken (/taken)",
            callback_data=f"taken:{rid}",
        )
    )
    return kb
