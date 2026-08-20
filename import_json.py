import asyncio
import sys
import os
from database.db import Database
from services.importer import import_telegram_json
from utils.formatters import format_currency, format_date_uz
import config

async def main():
    if len(sys.argv) < 2:
        print("Foydalanish: python import_json.py <result.json_fayl_yo'li> [chat_id]")
        print("Misol: python import_json.py result.json")
        return

    file_path = sys.argv[1]
    override_chat_id = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].lstrip('-').isdigit() else None

    if not os.path.exists(file_path):
        print(f"Xatolik: Fayl topilmadi: {file_path}")
        return

    print(f"Fayl yuklanmoqda: {file_path}...")
    db = Database(config.DATABASE_PATH)
    await db.init_db()

    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    result = await import_telegram_json(db, content, override_chat_id=override_chat_id)

    if "error" in result:
        print(f"❌ Xatolik: {result['error']}")
        return

    print("\n" + "="*50)
    print("✅ Tarixiy shartnomalar muvaffaqiyatli import qilindi!")
    print("="*50)
    print(f"🏢 Guruh nomi:          {result['chat_title']}")
    print(f"📩 Ko'rib chiqilgan xabarlar: {result['total_messages']} ta")
    print(f"📝 Saqlangan shartnomalar:    {result['imported_contracts']} ta")
    print(f"⏭ O'tkazib yuborilganlar:     {result['skipped_messages']} ta")
    print(f"📅 Boshlanish sanasi:         {format_date_uz(result['earliest_date'])}")
    print(f"📅 Tugash sanasi:             {format_date_uz(result['latest_date'])}")
    print("="*50)

    # Show overall db stats
    stats = await db.get_db_overall_summary()
    print("\n📊 BAZANING HOZIRGI HOLATI:")
    print(f"• Jami shartnomalar: {stats.get('total_contracts', 0)} ta")
    print(f"• Jami savdo summasi: {format_currency(stats.get('total_amount', 0))}")
    print(f"• Faol sotuvchilar: {stats.get('total_sellers', 0)} nafar")
    print("="*50 + "\n")

if __name__ == "__main__":
    asyncio.run(main())
