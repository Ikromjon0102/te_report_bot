"""
UserBot orqali guruh tarixidagi barcha eski shartnomalarni avtomatik skanerlash skripti.
Foydalanish uchun https://my.telegram.org saytidan API_ID va API_HASH olinadi.
"""
import asyncio
import os
import sys
from telethon import TelegramClient
from telethon.tl.types import MessageMediaPhoto

from database.db import Database
from database.models import Contract
from services.parser import parse_contract_message
from utils.formatters import format_currency, format_date_uz
import config

async def sync_group_history(api_id: int, api_hash: str, group_identifier: str, limit: int = None):
    client = TelegramClient('session_history_sync', api_id, api_hash)
    await client.start()

    print("Telegramga muvaffaqiyatli ulandi!")
    db = Database(config.DATABASE_PATH)
    await db.init_db()

    print(f"Guruh qidirilmoqda: {group_identifier}...")
    try:
        entity = await client.get_entity(group_identifier)
    except Exception as e:
        print(f"Guruhni topishda xatolik: {e}")
        await client.disconnect()
        return

    chat_id = entity.id
    chat_title = getattr(entity, 'title', str(group_identifier))
    print(f"Guruh topildi: {chat_title} (ID: {chat_id})")
    print("Xabarlar tahlil qilinmoqda, kuting...")

    imported_contracts = []
    total_messages = 0
    skipped_messages = 0

    async for message in client.iter_messages(entity, limit=limit):
        total_messages += 1
        raw_text = message.text or message.message or ""
        
        if not raw_text or len(raw_text.strip()) < 5:
            skipped_messages += 1
            continue

        default_date = message.date.strftime('%Y-%m-%d') if message.date else None
        parsed = parse_contract_message(raw_text, default_date=default_date)

        if not parsed or parsed['amount'] <= 0:
            skipped_messages += 1
            continue

        sender = await message.get_sender()
        sender_id = sender.id if sender else 0
        sender_username = getattr(sender, 'username', None)
        sender_name = f"{getattr(sender, 'first_name', '')} {getattr(sender, 'last_name', '')}".strip() or "Noma'lum"

        contract = Contract(
            id=None,
            telegram_message_id=message.id,
            chat_id=chat_id,
            chat_title=chat_title,
            sender_id=sender_id,
            sender_username=sender_username,
            sender_name=sender_name,
            customer_name=parsed.get('customer_name'),
            customer_phone=parsed.get('customer_phone'),
            device_name=parsed.get('device_name', 'Qurilma'),
            amount=parsed['amount'],
            contract_date=parsed['contract_date'],
            photo_id=None,
            raw_text=raw_text,
            is_imported=1
        )
        imported_contracts.append(contract)

        if len(imported_contracts) % 50 == 0:
            print(f"-> {len(imported_contracts)} ta shartnoma topildi...")

    # Batch save to DB
    count = await db.batch_add_contracts(imported_contracts)
    await db.register_group(chat_id, chat_title)

    print("\n" + "="*50)
    print("✅ Guruh tarixi muvaffaqiyatli sinxronizatsiya qilindi!")
    print("="*50)
    print(f"🏢 Guruh:                    {chat_title}")
    print(f"📩 Ko'rib chiqilgan xabarlar: {total_messages} ta")
    print(f"📝 Saqlangan shartnomalar:    {count} ta")
    print(f"⏭ O'tkazib yuborilganlar:     {skipped_messages} ta")
    print("="*50)

    await client.disconnect()

if __name__ == "__main__":
    print("=== TELEGRAM GURUH TARIXINI SINXRONIZATSIYA QILISH ===")
    api_id_env = os.getenv("API_ID")
    api_hash_env = os.getenv("API_HASH")

    api_id = int(api_id_env) if api_id_env else None
    if not api_id:
        val = input("Telegram API_ID kiriting (https://my.telegram.org): ").strip()
        api_id = int(val) if val.isdigit() else 0

    api_hash = api_hash_env or input("Telegram API_HASH kiriting: ").strip()
    group_target = input("Guruh username (masalan: @mygroup) yoki ID: ").strip()

    if api_id and api_hash and group_target:
        asyncio.run(sync_group_history(api_id, api_hash, group_target))
    else:
        print("Xatolik: Ma'lumotlar to'liq kiritilmadi.")
