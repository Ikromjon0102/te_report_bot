import logging
from telegram import Update
from telegram.ext import ContextTypes, MessageHandler, ChatMemberHandler, filters

from database.db import Database
from database.models import Contract
from services.parser import parse_contract_message
from utils.formatters import format_currency
import config

logger = logging.getLogger(__name__)

WELCOME_TEXT = (
    "👋 <b>Assalomu alaykum! Shartnoma va Savdo Hisoboti Boti guruhga muvaffaqiyatli ulanti.</b>\n\n"
    "📌 <b>Bot qanday ishlaydi?</b>\n"
    "1️⃣ Xodimlar har bir sotilgan mahsulot rasmi tagiga (yoki oddiy matn qilib) shartnoma ma'lumotlarini tashlaydi:\n"
    "<code>Xalikov Olimjon\n+998941747431\nIphone 13pro\n4.600.000\n19.08.2026</code>\n"
    "2️⃣ Bot avtomatik taniydi, saqlaydi va ✍️ reaktsiyasini qoldiradi.\n"
    "3️⃣ Har kuni <b>soat 22:00 da</b> kunlik savdo hisoboti guruhga avtomatik yuboriladi.\n\n"
    "👨‍💼 <b>Guruh Adminlari uchun:</b>\n"
    "Botning shaxsiy chatiga (DM) o'tib <code>/menu</code> yuboring, o'zingiz boshqaradigan guruh hisobotlarini va Excel fayllarni yuklab oling!"
)

async def on_bot_status_change(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = update.my_chat_member
    if not result or not result.chat or result.chat.type not in ("group", "supergroup"):
        return

    db: Database = context.bot_data["db"]
    new_status = result.new_chat_member.status

    if new_status in ("member", "administrator"):
        await db.register_group(
            chat_id=result.chat.id,
            chat_title=result.chat.title or "Guruh"
        )
        logger.info(f"Bot joined group: {result.chat.title} ({result.chat.id})")

        # Register group admins
        try:
            admins = await result.chat.get_administrators()
            for adm in admins:
                if adm.user and not adm.user.is_bot:
                    await db.register_group_admin(
                        chat_id=result.chat.id,
                        user_id=adm.user.id,
                        user_name=adm.user.full_name,
                        user_username=adm.user.username
                    )
        except Exception as e:
            logger.debug(f"Failed to register group admins on join: {e}")

        # Send welcome instructions message to group
        try:
            await context.bot.send_message(
                chat_id=result.chat.id,
                text=WELCOME_TEXT,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning(f"Could not send welcome message to group {result.chat.id}: {e}")

    elif new_status in ("left", "kicked"):
        await db.update_group_settings(chat_id=result.chat.id, is_active=0)
        logger.info(f"Bot left group: {result.chat.title} ({result.chat.id})")

async def process_contract_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message or update.edited_message
    if not message or not message.chat or message.chat.type not in ("group", "supergroup"):
        return

    db: Database = context.bot_data["db"]

    # Auto-register group
    await db.register_group(
        chat_id=message.chat.id,
        chat_title=message.chat.title or "Noma'lum guruh"
    )

    # Register admin if sender is an admin
    if message.from_user:
        try:
            member = await message.chat.get_member(message.from_user.id)
            if member.status in ("administrator", "creator"):
                await db.register_group_admin(
                    chat_id=message.chat.id,
                    user_id=message.from_user.id,
                    user_name=message.from_user.full_name,
                    user_username=message.from_user.username
                )
        except Exception:
            pass

    # Get text from text or caption
    raw_text = message.text or message.caption or ""
    if not raw_text or len(raw_text.strip()) < 5:
        return

    # Extract photo if present
    photo_id = message.photo[-1].file_id if message.photo else None

    # Parse contract details
    parsed = parse_contract_message(raw_text)
    if not parsed or parsed.get('amount', 0) <= 0:
        return

    # Extract sender details
    sender = message.from_user
    sender_id = sender.id if sender else 0
    sender_username = sender.username if sender else None
    sender_name = sender.full_name if sender else "Noma'lum"

    contract = Contract(
        id=None,
        telegram_message_id=message.message_id,
        chat_id=message.chat.id,
        chat_title=message.chat.title or "Guruh",
        sender_id=sender_id,
        sender_username=sender_username,
        sender_name=sender_name,
        customer_name=parsed.get('customer_name'),
        customer_phone=parsed.get('customer_phone'),
        device_name=parsed.get('device_name', 'Qurilma'),
        amount=parsed['amount'],
        contract_date=parsed['contract_date'],
        photo_id=photo_id,
        raw_text=raw_text,
        is_imported=0
    )

    is_new, contract_id = await db.add_or_update_contract(contract)
    action_str = "saqlandi" if is_new else "yangilandi"
    logger.info(f"Contract #{contract_id} {action_str}: {contract.device_name} - {contract.amount} UZS (Group: {message.chat.title})")

    # 1. Telegram Message Reaction (if enabled)
    if config.AUTO_REACTION:
        try:
            await message.set_reaction(["✍️"])
        except Exception:
            try:
                await message.set_reaction(["👍"])
            except Exception:
                pass

    # 2. Confirmation Reply (if enabled)
    if config.NOTIFY_CONFIRMATION:
        try:
            reply_txt = (
                f"✅ <b>Shartnoma {action_str}:</b>\n"
                f"📱 <b>Qurilma:</b> {contract.device_name}\n"
                f"💰 <b>Summa:</b> {format_currency(contract.amount)}"
            )
            if contract.customer_name:
                reply_txt += f"\n👤 <b>Mijoz:</b> {contract.customer_name}"
            if contract.customer_phone:
                reply_txt += f"\n📞 <b>Tel:</b> {contract.customer_phone}"

            await message.reply_html(reply_txt)
        except Exception as e:
            logger.debug(f"Failed to send confirmation reply: {e}")

def get_group_tracker_handlers():
    group_filter = filters.ChatType.GROUPS & (filters.TEXT | filters.CAPTION | filters.PHOTO)
    return [
        ChatMemberHandler(on_bot_status_change, ChatMemberHandler.MY_CHAT_MEMBER),
        MessageHandler(group_filter, process_contract_message)
    ]
