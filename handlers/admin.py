import io
import json
import logging
from aiogram import Router, F, Bot
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    BufferedInputFile
)
from aiogram.filters import CommandStart, Command
from aiogram.enums import ChatType

from database.db import Database
from services.importer import import_telegram_json
from utils.formatters import format_currency, format_date_uz
import config

logger = logging.getLogger(__name__)

router = Router(name="admin")

def get_admin_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 Bugun", callback_data="rep_today"),
                InlineKeyboardButton(text="📅 Kecha", callback_data="rep_yesterday")
            ],
            [
                InlineKeyboardButton(text="📆 Haftalik", callback_data="rep_week"),
                InlineKeyboardButton(text="🗓 Oylik", callback_data="rep_month")
            ],
            [
                InlineKeyboardButton(text="📈 Yillik", callback_data="rep_year"),
                InlineKeyboardButton(text="📥 Excel hisobot", callback_data="rep_excel")
            ],
            [
                InlineKeyboardButton(text="🔄 Guruh tarixini yuklash (JSON)", callback_data="adm_import_info")
            ],
            [
                InlineKeyboardButton(text="👥 Guruhlar ro'yxati", callback_data="adm_groups"),
                InlineKeyboardButton(text="📊 Umumiy baza holati", callback_data="adm_overall")
            ]
        ]
    )

@router.message(CommandStart(), F.chat.type == ChatType.PRIVATE)
async def cmd_start(message: Message, db: Database):
    welcome_text = (
        f"Assalomu alaykum, <b>{message.from_user.full_name}</b>!\n\n"
        "🤖 <b>Shartnoma va Savdo Hisoboti Boti</b>ga xush kelibsiz.\n\n"
        "📌 <b>Bot imkoniyatlari:</b>\n"
        "• Do'kon Telegram guruhiga tashlangan har bir shartnomani (telefon/qurilma savdosi) avtomatik ushlab, bazaga saqlaydi.\n"
        "• Har kuni <b>soat 22:00 (10:00 PM)</b> da guruhga va sizga kunlik hisobotni avtomatik yuboradi.\n"
        "• Kunlik, haftalik, oylik va yillik hisobotlarni shakllantiradi.\n"
        "• Barcha ma'lumotlarni <b>Excel (.xlsx)</b> fayl ko'rinishida chiqarib beradi.\n"
        "• Eski 5-6 oylik ma'lumotlarni <b>JSON</b> fayl orqali bir zumda bazaga yuklab beradi.\n\n"
        "Quyidagi tugmalar orqali hisobotlarni ko'rishingiz mumkin:"
    )
    await message.reply(welcome_text, parse_mode="HTML", reply_markup=get_admin_main_keyboard())

@router.message(Command("menu"), F.chat.type == ChatType.PRIVATE)
async def cmd_menu(message: Message):
    await message.reply(
        "📱 <b>Asosiy boshqaruv menyusi:</b>",
        parse_mode="HTML",
        reply_markup=get_admin_main_keyboard()
    )

@router.message(Command("help"))
async def cmd_help(message: Message):
    help_text = (
        "📖 <b>Botdan foydalanish bo'yicha qo'llanma:</b>\n\n"
        "1️⃣ <b>Guruhga ulash:</b>\n"
        "Botni do'kon xodimlari bo'lgan Telegram guruhga qo'shing va admin huquqini bering.\n\n"
        "2️⃣ <b>Shartnoma yuborish formati:</b>\n"
        "Xodimlar qurilma rasmi tagiga (yoki oddiy matn qilib) quyidagicha yuborishadi:\n"
        "<code>Xalikov Olimjon\n+998941747431\nIphone 13pro\n4.600.000\n19.08.2026</code>\n"
        "<i>(Mijoz ismi yoki sana yozilmagan bo'lsa ham bot to'g'ri ajratib oladi)</i>\n\n"
        "3️⃣ <b>Buyruqlar:</b>\n"
        "/bugun — Bugungi savdo hisoboti\n"
        "/kecha — Kechagi hisobot\n"
        "/haftalik — Oxirgi 7 kunlik hisobot\n"
        "/oylik — Joriy oy hisoboti\n"
        "/yillik — Joriy yil hisoboti\n"
        "/excel — Barcha shartnomalarni Excel (.xlsx) faylida yuklab olish\n"
        "/statistika — Umumiy statistika\n\n"
        "4️⃣ <b>Eski 5-6 oylik tarixni import qilish:</b>\n"
        "Telegram Desktop orqali guruh chat tarixini 'Machine-readable JSON' qilib eksport qiling va hosil bo'lgan <code>result.json</code> faylini ushbu botga to'g'ridan-to'g'ri fayl qilib yuboring!"
    )
    await message.reply(help_text, parse_mode="HTML")

@router.message(Command("statistika"))
async def cmd_overall_stat(message: Message, db: Database):
    summary = await db.get_db_overall_summary()
    total_contracts = summary.get('total_contracts', 0)
    total_amount = summary.get('total_amount', 0)
    first_date = summary.get('first_date')
    last_date = summary.get('last_date')
    total_groups = summary.get('total_groups', 0)
    total_sellers = summary.get('total_sellers', 0)

    date_range_str = "—"
    if first_date and last_date:
        date_range_str = f"{format_date_uz(first_date)} — {format_date_uz(last_date)}"

    text = (
        "📈 <b>UMUMIY BAZA STATISTIKASI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📝 <b>Jami shartnomalar soni:</b> <code>{total_contracts} ta</code>\n"
        f"💰 <b>Umumiy savdo summasi:</b> <code>{format_currency(total_amount)}</code>\n"
        f"📅 <b>Qamrab olingan davr:</b> {date_range_str}\n"
        f"🏢 <b>Ulangan guruhlar:</b> <code>{total_groups} ta</code>\n"
        f"👨‍💼 <b>Faol xodimlar:</b> <code>{total_sellers} nafar</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )
    await message.reply(text, parse_mode="HTML", reply_markup=get_admin_main_keyboard())

@router.message(Command("groups"))
async def cmd_groups(message: Message, db: Database):
    groups = await db.get_all_registered_groups()
    if not groups:
        await message.reply("Hozircha birorta guruh ulanmagan. Botni guruhga qo'shing.")
        return

    lines = ["👥 <b>Ulangan guruhlar ro'yxati:</b>\n"]
    for idx, g in enumerate(groups, 1):
        status = "✅ Faol" if g['is_active'] else "❌ Nofaol"
        lines.append(
            f"{idx}. <b>{g['chat_title']}</b>\n"
            f"   ID: <code>{g['chat_id']}</code> | Vaqt: <code>{g['report_time']}</code> | {status}"
        )
    await message.reply("\n".join(lines), parse_mode="HTML")

# Callbacks for Admin Panel
@router.callback_query(F.data == "adm_overall")
async def cb_overall_stat(callback: CallbackQuery, db: Database):
    summary = await db.get_db_overall_summary()
    total_contracts = summary.get('total_contracts', 0)
    total_amount = summary.get('total_amount', 0)
    first_date = summary.get('first_date')
    last_date = summary.get('last_date')
    total_groups = summary.get('total_groups', 0)
    total_sellers = summary.get('total_sellers', 0)

    date_range_str = "—"
    if first_date and last_date:
        date_range_str = f"{format_date_uz(first_date)} — {format_date_uz(last_date)}"

    text = (
        "📈 <b>UMUMIY BAZA STATISTIKASI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📝 <b>Jami shartnomalar:</b> <code>{total_contracts} ta</code>\n"
        f"💰 <b>Umumiy savdo summasi:</b> <code>{format_currency(total_amount)}</code>\n"
        f"📅 <b>Qamrab olingan davr:</b> {date_range_str}\n"
        f"🏢 <b>Ulangan guruhlar:</b> <code>{total_groups} ta</code>\n"
        f"👨‍💼 <b>Faol xodimlar:</b> <code>{total_sellers} nafar</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_admin_main_keyboard())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_admin_main_keyboard())
    await callback.answer()

@router.callback_query(F.data == "adm_groups")
async def cb_groups(callback: CallbackQuery, db: Database):
    groups = await db.get_all_registered_groups()
    if not groups:
        await callback.message.answer("Hozircha birorta guruh ulanmagan.")
        await callback.answer()
        return

    lines = ["👥 <b>Ulangan guruhlar ro'yxati:</b>\n"]
    for idx, g in enumerate(groups, 1):
        status = "✅ Faol" if g['is_active'] else "❌ Nofaol"
        lines.append(
            f"{idx}. <b>{g['chat_title']}</b>\n"
            f"   ID: <code>{g['chat_id']}</code> | Vaqt: <code>{g['report_time']}</code> | {status}"
        )
    text = "\n".join(lines)
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_admin_main_keyboard())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_admin_main_keyboard())
    await callback.answer()

@router.callback_query(F.data == "adm_import_info")
async def cb_import_info(callback: CallbackQuery):
    info_text = (
        "🔄 <b>Eski shartnomalarni yuklash (JSON Import):</b>\n\n"
        "1. Kompyuterda Telegram Desktop orqali do'kon guruhiga kiring.\n"
        "2. Yuqoridagi 3 nuqta (⋮) orqali <b>'Export chat history'</b> ni bosing.\n"
        "3. Format sifatida <b>'Machine-readable JSON'</b> ni tanlang va yuklab oling.\n"
        "4. Hosil bo'lgan <code>result.json</code> faylini menga to'g'ridan-to'g'ri xabar sifatida yuboring.\n\n"
        "⚡️ Bot barcha 5-6 oylik shartnomalarni bir zumda bazaga qo'shib chiqadi!"
    )
    await callback.message.answer(info_text, parse_mode="HTML")
    await callback.answer()

# Document handler for JSON import in private chat
@router.message(F.chat.type == ChatType.PRIVATE, F.document)
async def handle_json_document(message: Message, bot: Bot, db: Database):
    doc = message.document
    if not doc.file_name or not doc.file_name.lower().endswith(".json"):
        await message.reply("Iltimos, Telegram Desktop eksport qilgan <code>.json</code> faylini yuboring.", parse_mode="HTML")
        return

    status_msg = await message.reply("⏳ <b>Fayl yuklab olinmoqda va tahlil qilinmoqda...</b>\n<i>Bu bir necha soniya vaqt olishi mumkin.</i>", parse_mode="HTML")

    try:
        file_io = io.BytesIO()
        await bot.download(doc, destination=file_io)
        file_content = file_io.getvalue().decode("utf-8")

        result = await import_telegram_json(db, file_content)

        if "error" in result:
            await status_msg.edit_text(f"❌ <b>Xatolik yuz berdi:</b>\n{result['error']}", parse_mode="HTML")
            return

        success_text = (
            "✅ <b>Tarixiy ma'lumotlar muvaffaqiyatli import qilindi!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🏢 <b>Guruh:</b> {result['chat_title']}\n"
            f"📩 <b>Jami ko'rib chiqilgan xabarlar:</b> {result['total_messages']} ta\n"
            f"📝 <b>Muvaffaqiyatli saqlangan shartnomalar:</b> <code>{result['imported_contracts']} ta</code>\n"
            f"📅 <b>Sana oralig'i:</b> {format_date_uz(result['earliest_date'])} — {format_date_uz(result['latest_date'])}\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "Endi <b>Oylik</b>, <b>Yillik</b> va <b>Excel</b> hisobotlarda barcha o'tgan oylar ma'lumotlari to'liq ko'rinadi!"
        )
        await status_msg.edit_text(success_text, parse_mode="HTML", reply_markup=get_admin_main_keyboard())

    except Exception as e:
        logger.error(f"Error during json import: {e}", exc_info=True)
        await status_msg.edit_text(f"❌ <b>Faylni qayta ishlashda xatolik yuz berdi:</b>\n<code>{str(e)}</code>", parse_mode="HTML")
