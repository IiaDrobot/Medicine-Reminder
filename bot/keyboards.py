from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)


translations = {
    "add": {"ua": "➕ Додати", "de": "➕ Hinzufügen", "en": "➕ Add"},
    "list": {"ua": "📋 Список", "de": "📋 Liste", "en": "📋 List"},
    "delete": {"ua": "🗑 Видалити", "de": "🗑 Löschen", "en": "🗑 Delete"},
    "tz": {"ua": "🌍 Часовий пояс", "de": "🌍 Zeitzone", "en": "🌍 Timezone"},
    "history": {"ua": "📜 Історія", "de": "📜 Verlauf", "en": "📜 History"},
    "stats": {"ua": "📊 Статистика", "de": "📊 Statistik", "en": "📊 Stats"},
    "taken": {"ua": "✅ Прийняв", "de": "✅ Eingenommen", "en": "✅ Taken"},
}


def main_menu(lang: str = "ua") -> ReplyKeyboardMarkup:
    """Main menu"""
    kb = ReplyKeyboardMarkup(resize_keyboard=True)

    kb.row(
        KeyboardButton(f"{translations['add'][lang]} (/add)"),
        KeyboardButton(f"{translations['list'][lang]} (/list)")
    )

    kb.row(
        KeyboardButton(f"{translations['delete'][lang]} (/delete)"),
        KeyboardButton(f"{translations['tz'][lang]} (/tz)")
    )

    kb.row(
        KeyboardButton(f"{translations['history'][lang]} (/history)"),
        KeyboardButton(f"{translations['stats'][lang]} (/stats)")
    )

    return kb


def taken_kb(rid: int, lang: str = "ua") -> InlineKeyboardMarkup:
    """'Accepted' confirmation button in the selected language'"""
    kb = InlineKeyboardMarkup()
    kb.add(
        InlineKeyboardButton(
            text=translations["taken"][lang],
            callback_data=f"taken:{rid}",
        )
    )
    return kb
