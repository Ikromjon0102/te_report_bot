import io
import json
import logging
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler, MessageHandler, filters

from database.db import Database, normalize_chat_id
from services.importer import import_telegram_json
from utils.formatters import format_currency, format_date_uz
import config

logger = logging.getLogger(__name__)

def is_user_super_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS if config.ADMIN_IDS else True

def get_admin_main_keyboard(is_super: bool = False, managed_groups: list = None) -> InlineKeyboardMarkup:
    keyboard = [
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
        ]
    ]

    if is_super:
        keyboard.append([
            InlineKeyboardButton(text="👑 SuperAdmin: Guruhlar va Foydalanuvchilar", callback_data="adm_overall")
        ])
    elif managed_groups and len(managed_groups) > 1:
        keyboard.append([
            InlineKeyboardButton(text="👥 Mening guruhlarim", callback_data="adm_my_groups")
        ])

    return InlineKeyboardMarkup(keyboard)

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    user = update.effective_user
    user_id = user.id if user else 0
    user_name = user.full_name if user else "Foydalanuvchi"

    db: Database = context.bot_data["db"]
    is_super = is_user_super_admin(user_id)
    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)

    role_title = "👑 <b>SuperAdmin</b>" if is_super else ("👨‍💼 <b>Guruh Admini</b>" if managed_groups else "👤 <b>Foydalanuvchi</b>")

    welcome_text = (
        f"Assalomu alaykum, <b>{user_name}</b>!\n"
        f"Maqomingiz: {role_title}\n\n"
        "🤖 <b>Shartnoma va Savdo Hisoboti Boti</b>ga xush kelibsiz.\n\n"
        "📌 <b>Bot imkoniyatlari:</b>\n"
        "• Do'kon Telegram guruhiga tashlangan har bir shartnomani (telefon/qurilma savdosi) avtomatik ushlab, bazaga saqlaydi.\n"
        "• Har kuni <b>soat 22:00 (10:00 PM)</b> da kunlik hisobotni guruhga va adminlarga avtomatik yuboradi.\n"
        "• Kunlik, haftalik, oylik va yillik hisobotlarni shakllantiradi.\n"
        "• Barcha ma'lumotlarni <b>Excel (.xlsx)</b> fayl ko'rinishida chiqarib beradi.\n"
        "• Eski 5-6 oylik ma'lumotlarni <b>JSON</b> fayl orqali bir zumda bazaga yuklab beradi.\n\n"
        "Quyidagi tugmalar orqali hisobotlarni ko'rishingiz mumkin:"
    )
    await msg.reply_html(welcome_text, reply_markup=get_admin_main_keyboard(is_super, managed_groups))

async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    user_id = update.effective_user.id if update.effective_user else 0
    db: Database = context.bot_data["db"]
    is_super = is_user_super_admin(user_id)
    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)

    await msg.reply_html(
        "📱 <b>Asosiy boshqaruv menyusi:</b>",
        reply_markup=get_admin_main_keyboard(is_super, managed_groups)
    )

async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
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
    await msg.reply_html(help_text)

async def cmd_overall_stat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    msg = update.effective_message
    user_id = update.effective_user.id if update.effective_user else 0
    is_super = is_user_super_admin(user_id)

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
        "📈 <b>UMUMIY BAZA STATISTIKASI (SUPERADMIN)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📝 <b>Jami shartnomalar soni:</b> <code>{total_contracts} ta</code>\n"
        f"💰 <b>Umumiy savdo summasi:</b> <code>{format_currency(total_amount)}</code>\n"
        f"📅 <b>Qamrab olingan davr:</b> {date_range_str}\n"
        f"🏢 <b>Ulangan guruhlar:</b> <code>{total_groups} ta</code>\n"
        f"👨‍💼 <b>Jami faol foydalanuvchilar (xodimlar):</b> <code>{total_sellers} nafar</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )
    await msg.reply_html(text, reply_markup=get_admin_main_keyboard(is_super))

async def cmd_groups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    msg = update.effective_message
    user_id = update.effective_user.id if update.effective_user else 0
    is_super = is_user_super_admin(user_id)

    groups = await db.get_all_registered_groups() if is_super else await db.get_user_managed_groups(user_id)
    if not groups:
        await msg.reply_text("Hozircha birorta ulangan guruh mavjud emas.")
        return

    lines = ["👥 <b>Ulangan guruhlar ro'yxati:</b>\n"]
    for idx, g in enumerate(groups, 1):
        status = "✅ Faol" if g['is_active'] else "❌ Nofaol"
        lines.append(
            f"{idx}. <b>{g['chat_title']}</b>\n"
            f"   ID: <code>{g['chat_id']}</code> | Vaqt: <code>{g['report_time']}</code> | {status}"
        )
    await msg.reply_html("\n".join(lines))

async def cb_overall_stat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    user_id = update.effective_user.id if update.effective_user else 0
    is_super = is_user_super_admin(user_id)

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
        "📈 <b>UMUMIY BAZA STATISTIKASI (SUPERADMIN)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📝 <b>Jami shartnomalar:</b> <code>{total_contracts} ta</code>\n"
        f"💰 <b>Umumiy savdo summasi:</b> <code>{format_currency(total_amount)}</code>\n"
        f"📅 <b>Qamrab olingan davr:</b> {date_range_str}\n"
        f"🏢 <b>Ulangan guruhlar:</b> <code>{total_groups} ta</code>\n"
        f"👨‍💼 <b>Jami faol foydalanuvchilar (xodimlar):</b> <code>{total_sellers} nafar</code>\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_admin_main_keyboard(is_super))
    except Exception:
        await query.message.reply_html(text, reply_markup=get_admin_main_keyboard(is_super))
    await query.answer()

async def cb_import_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    info_text = (
        "🔄 <b>Eski shartnomalarni yuklash (JSON Import):</b>\n\n"
        "1. Kompyuterda Telegram Desktop orqali do'kon guruhiga kiring.\n"
        "2. Yuqoridagi 3 nuqta (⋮) orqali <b>'Export chat history'</b> ni bosing.\n"
        "3. Format sifatida <b>'Machine-readable JSON'</b> ni tanlang va yuklab oling.\n"
        "4. Hosil bo'lgan <code>result.json</code> faylini menga to'g'ridan-to'g'ri xabar sifatida yuboring.\n\n"
        "⚡️ Bot barcha 5-6 oylik shartnomalarni bir zumda bazaga qo'shib chiqadi!"
    )
    await query.message.reply_html(info_text)
    await query.answer()

async def handle_json_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    msg = update.message
    doc = msg.document
    if not doc or not doc.file_name or not doc.file_name.lower().endswith(".json"):
        await msg.reply_html("Iltimos, Telegram Desktop eksport qilgan <code>.json</code> faylini yuboring.")
        return

    status_msg = await msg.reply_html("⏳ <b>Fayl yuklab olinmoqda va tahlil qilinmoqda...</b>\n<i>Bu bir necha soniya vaqt olishi mumkin.</i>")

    try:
        tg_file = await context.bot.get_file(doc.file_id)
        file_bytes = await tg_file.download_as_bytearray()
        file_content = file_bytes.decode("utf-8")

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
        await status_msg.edit_text(success_text, parse_mode="HTML", reply_markup=get_admin_main_keyboard(is_user_super_admin(update.effective_user.id)))

    except Exception as e:
        logger.error(f"Error during json import: {e}", exc_info=True)
        await status_msg.edit_text(f"❌ <b>Faylni qayta ishlashda xatolik yuz berdi:</b>\n<code>{str(e)}</code>", parse_mode="HTML")

def get_admin_handlers():
    private_filter = filters.ChatType.PRIVATE
    return [
        CommandHandler("start", cmd_start, filters=private_filter),
        CommandHandler("menu", cmd_menu, filters=private_filter),
        CommandHandler("help", cmd_help),
        CommandHandler("statistika", cmd_overall_stat),
        CommandHandler("groups", cmd_groups),
        CallbackQueryHandler(cb_overall_stat, pattern="^adm_overall$"),
        CallbackQueryHandler(cb_import_info, pattern="^adm_import_info$"),
        MessageHandler(private_filter & filters.Document.ALL, handle_json_document),
    ]
