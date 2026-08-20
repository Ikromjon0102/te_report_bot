import logging
from aiogram import Router, F, Bot
from aiogram.types import Message, ReactionTypeEmoji, ChatMemberUpdated
from aiogram.enums import ChatType

from database.db import Database
from database.models import Contract
from services.parser import parse_contract_message
from utils.formatters import format_currency
import config

logger = logging.getLogger(__name__)

router = Router(name="group_tracker")

async def process_contract_message(message: Message, bot: Bot, db: Database, is_edit: bool = False):
    # Only process in groups and supergroups
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return

    # Auto-register group
    await db.register_group(
        chat_id=message.chat.id,
        chat_title=message.chat.title or "Noma'lum guruh"
    )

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
            await message.react([ReactionTypeEmoji(emoji="✍️")])
        except Exception:
            try:
                await message.react([ReactionTypeEmoji(emoji="👍")])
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

            await message.reply(reply_txt, parse_mode="HTML")
        except Exception as e:
            logger.debug(f"Failed to send confirmation reply: {e}")

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def on_group_message(message: Message, bot: Bot, db: Database):
    await process_contract_message(message, bot, db, is_edit=False)

@router.edited_message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def on_group_message_edited(message: Message, bot: Bot, db: Database):
    await process_contract_message(message, bot, db, is_edit=True)

@router.my_chat_member()
async def on_bot_added_to_chat(event: ChatMemberUpdated, db: Database):
    """Triggered when bot is added to or removed from a group."""
    if event.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        if event.new_chat_member.status in ("member", "administrator"):
            await db.register_group(
                chat_id=event.chat.id,
                chat_title=event.chat.title or "Guruh"
            )
            logger.info(f"Bot joined/promoted in group: {event.chat.title} ({event.chat.id})")
        elif event.new_chat_member.status in ("left", "kicked"):
            await db.update_group_settings(chat_id=event.chat.id, is_active=0)
            logger.info(f"Bot left group: {event.chat.title} ({event.chat.id})")
