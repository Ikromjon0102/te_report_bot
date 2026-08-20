import io
import json
import logging
import re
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
            InlineKeyboardButton(text="⚙️ Avto-hisobot vaqtini sozlash", callback_data="adm_time_menu"),
            InlineKeyboardButton(text="🔄 JSON tarix yuklash", callback_data="adm_import_info")
        ]
    ]

    if is_super:
        keyboard.append([
            InlineKeyboardButton(text="👑 SuperAdmin: Guruhlar va Foydalanuvchilar", callback_data="adm_overall")
        ])

    return InlineKeyboardMarkup(keyboard)

def get_time_preset_keyboard(chat_id: int, current_time: str = '22:00') -> InlineKeyboardMarkup:
    presets = ['19:00', '20:00', '20:30', '21:00', '21:30', '22:00', '22:30', '23:00']
    buttons = []
    row = []
    for p in presets:
        mark = "✅ " if p == current_time else ""
        row.append(InlineKeyboardButton(f"{mark}{p}", callback_data=f"settime_{chat_id}_{p}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    buttons.append([InlineKeyboardButton("⬅️ Ortga menyuga", callback_data="adm_back_menu")])
    return InlineKeyboardMarkup(buttons)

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
        "• Do'kon Telegram guruhiga tashlangan har bir shartnomani avtomatik ushlab, bazaga saqlaydi.\n"
        "• Har bir guruh uchun belgilangan <b>avto-hisobot vaqtida</b> kunlik savdo hisobotini guruhga avtomatik yuboradi.\n"
        "• Kunlik, haftalik, oylik va yillik hisobotlarni hamda Excel (.xlsx) fayllarini chiqarib beradi.\n"
        "• Eski tarixiy shartnomalarni JSON fayl orqali bir zumda bazaga yuklab beradi.\n\n"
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
        "<code>Xalikov Olimjon\n+998941747431\nIphone 13pro\n4.600.000\n19.08.2026</code>\n\n"
        "3️⃣ <b>Kunlik avto-hisobot vaqtini o'zgartirish:</b>\n"
        "Guruh chatida <code>/vaqt 21:30</code> shaklida yuboring yoki DM da <b>⚙️ Avto-hisobot vaqtini sozlash</b> tugmasini bosing!\n\n"
        "4️⃣ <b>Buyruqlar:</b>\n"
        "/bugun — Bugungi savdo hisoboti\n"
        "/kecha — Kechagi hisobot\n"
        "/haftalik — Oxirgi 7 kunlik hisobot\n"
        "/oylik — Joriy oy hisoboti\n"
        "/yillik — Joriy yil hisoboti\n"
        "/excel — Barcha shartnomalarni Excel (.xlsx) faylida yuklab olish\n"
        "/vaqt 21:30 — Guruh avto-hisobot vaqtini o'zgartirish\n"
        "/statistika — Umumiy statistika"
    )
    await msg.reply_html(help_text)

async def cmd_set_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    msg = update.effective_message
    user_id = update.effective_user.id if update.effective_user else 0
    is_super = is_user_super_admin(user_id)

    # Check command arguments (e.g. /vaqt 21:30)
    args = context.args
    target_time = None
    if args and len(args) > 0:
        raw_arg = args[0].strip()
        if re.match(r"^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$", raw_arg):
            parts = raw_arg.split(":")
            target_time = f"{int(parts[0]):02d}:{int(parts[1]):02d}"

    # If inside Group chat
    if msg.chat and msg.chat.type in ("group", "supergroup"):
        # Check if sender is group admin
        try:
            member = await msg.chat.get_member(user_id)
            if member.status not in ("administrator", "creator") and not is_super:
                await msg.reply_text("❌ Ushbu buyruqni faqat guruh adminlari bajara oladi.")
                return
        except Exception:
            pass

        if target_time:
            await db.update_group_settings(chat_id=msg.chat.id, report_time=target_time)
            await msg.reply_html(f"✅ <b>{msg.chat.title}</b> guruhining kunlik avto-hisobot vaqti <b>{target_time}</b> ga o'zgartirildi!")
        else:
            group_info = await db.get_group(msg.chat.id)
            cur_t = group_info.get("report_time", "22:00") if group_info else "22:00"
            await msg.reply_html(
                f"⚙️ <b>{msg.chat.title}</b> guruhining joriy avto-hisobot vaqti: <b>{cur_t}</b>\n\n"
                f"O'zgartirish uchun: <code>/vaqt 21:30</code> shaklida yuboring!"
            )
        return

    # If in Private Chat
    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)
    if not managed_groups:
        await msg.reply_text("Siz birorta ham faol guruh admini emassiz.")
        return

    selected_chat_id = context.user_data.get("selected_chat_id")
    target_group = None
    for g in managed_groups:
        if g["chat_id"] == selected_chat_id:
            target_group = g
            break
    if not target_group:
        target_group = managed_groups[0]

    if target_time:
        await db.update_group_settings(chat_id=target_group["chat_id"], report_time=target_time)
        await msg.reply_html(f"✅ <b>{target_group['chat_title']}</b> guruhining kunlik avto-hisobot vaqti <b>{target_time}</b> ga o'zgartirildi!")
    else:
        cur_t = target_group.get("report_time", "22:00")
        await msg.reply_html(
            f"⚙️ <b>{target_group['chat_title']}</b> guruhi uchun avto-hisobot vaqtini tanlang:\n"
            f"Joriy o'rnatilgan vaqt: <b>{cur_t}</b>",
            reply_markup=get_time_preset_keyboard(target_group["chat_id"], cur_t)
        )

async def cb_time_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    user_id = update.effective_user.id
    is_super = is_user_super_admin(user_id)

    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)
    if not managed_groups:
        await query.answer("Siz birorta ham faol guruh admini emassiz.", show_alert=True)
        return

    selected_chat_id = context.user_data.get("selected_chat_id")
    target_group = None
    for g in managed_groups:
        if g["chat_id"] == selected_chat_id:
            target_group = g
            break
    if not target_group:
        target_group = managed_groups[0]

    cur_t = target_group.get("report_time", "22:00")
    text = (
        f"⚙️ <b>AVTO-HISOBOT VAQTINI SOZLASH</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🏢 <b>Guruh:</b> {target_group['chat_title']}\n"
        f"🕒 <b>Joriy avto-hisobot vaqti:</b> <code>{cur_t}</code>\n\n"
        "Yangi hisobot vaqtini tanlang yoki DM chatda <code>21:45</code> ko'rinishida yozib yuboring:"
    )
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_time_preset_keyboard(target_group["chat_id"], cur_t))
    except Exception:
        await query.message.reply_html(text, reply_markup=get_time_preset_keyboard(target_group["chat_id"], cur_t))
    await query.answer()

async def cb_set_time_preset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data  # settime_{chat_id}_{HH:MM}
    parts = data.split("_")
    if len(parts) < 3:
        await query.answer()
        return

    chat_id = int(parts[1])
    new_time = parts[2]

    db: Database = context.bot_data["db"]
    await db.update_group_settings(chat_id=chat_id, report_time=new_time)

    group_info = await db.get_group(chat_id)
    g_title = group_info.get("chat_title", "Guruh") if group_info else "Guruh"

    await query.answer(f"✅ Avto-hisobot vaqti {new_time} ga o'zgartirildi!", show_alert=True)

    user_id = update.effective_user.id
    is_super = is_user_super_admin(user_id)
    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)

    text = (
        f"✅ <b>AVTO-HISOBOT VAQTI O'ZGARTIRILDI!</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🏢 <b>Guruh:</b> {g_title}\n"
        f"🕒 <b>Yangi hisobot vaqti:</b> <code>{new_time}</code>\n\n"
        f"Har kuni soat <b>{new_time}</b> da ushbu guruhga avtomatik kunlik savdo hisoboti yuboriladi."
    )
    await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_admin_main_keyboard(is_super, managed_groups))

async def cb_back_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    user_id = update.effective_user.id
    is_super = is_user_super_admin(user_id)
    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)

    await query.edit_message_text(
        "📱 <b>Asosiy boshqaruv menyusi:</b>",
        parse_mode="HTML",
        reply_markup=get_admin_main_keyboard(is_super, managed_groups)
    )
    await query.answer()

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
            f"   ID: <code>{g['chat_id']}</code> | Avto-hisobot vaqti: <code>{g.get('report_time', '22:00')}</code> | {status}"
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
        CommandHandler(["vaqt", "settime"], cmd_set_time),
        CommandHandler("statistika", cmd_overall_stat),
        CommandHandler("groups", cmd_groups),
        CallbackQueryHandler(cb_time_menu, pattern="^adm_time_menu$"),
        CallbackQueryHandler(cb_set_time_preset, pattern="^settime_"),
        CallbackQueryHandler(cb_back_menu, pattern="^adm_back_menu$"),
        CallbackQueryHandler(cb_overall_stat, pattern="^adm_overall$"),
        CallbackQueryHandler(cb_import_info, pattern="^adm_import_info$"),
        MessageHandler(private_filter & filters.Document.ALL, handle_json_document),
    ]
