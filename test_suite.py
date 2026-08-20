import sys
import io
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

import asyncio
import os
import json
from database.db import Database, normalize_chat_id
from database.models import Contract
from services.parser import parse_contract_message
from services.report_service import get_daily_report, get_weekly_report, get_monthly_report, get_yearly_report
from services.excel_service import generate_contracts_excel
from services.importer import import_telegram_json

TEST_DB_PATH = "test_bot_database.sqlite3"

async def run_tests():
    print("="*60)
    print("INTEGRATION & UNIT TESTS BOSHLANDI...")
    print("="*60)

    # 1. Clean previous test DB if any
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)

    db = Database(TEST_DB_PATH)
    await db.init_db()
    print("[OK] 1. Database yaratildi va jadvallar ishga tushdi.")

    # 2. Test Parser
    test_messages = [
        {
            "raw": "Xalikov Olimjon\n+998941747431\nIphone 13pro\n4.600.000\n19.08.2026",
            "expected_phone": "+998941747431",
            "expected_device": "Iphone 13pro",
            "expected_amount": 4600000,
            "expected_date": "2026-08-19",
            "expected_name": "Xalikov Olimjon"
        },
        {
            "raw": "+998704736939\nSamsung A57\n3.400.000\n19.08.2026",
            "expected_phone": "+998704736939",
            "expected_device": "Samsung A57",
            "expected_amount": 3400000,
            "expected_date": "2026-08-19",
            "expected_name": None
        },
        {
            "raw": "Mirjalolova Malika\n+998990113115\nIphone 13 pro max\n1.000.000\n18.08.2026",
            "expected_phone": "+998990113115",
            "expected_device": "Iphone 13 pro max",
            "expected_amount": 1000000,
            "expected_date": "2026-08-18",
            "expected_name": "Mirjalolova Malika"
        },
        {
            "raw": "Rayimov Xayrillo\n+998936725943\nIphone 13 pro max\n2.960.000\n18.08.2026",
            "expected_phone": "+998936725943",
            "expected_device": "Iphone 13 pro max",
            "expected_amount": 2960000,
            "expected_date": "2026-08-18",
            "expected_name": "Rayimov Xayrillo"
        }
    ]

    for idx, tm in enumerate(test_messages, 1):
        parsed = parse_contract_message(tm["raw"])
        assert parsed is not None, f"Parser failed for test {idx}"
        assert parsed["amount"] == tm["expected_amount"], f"Amount mismatch: {parsed['amount']} != {tm['expected_amount']}"
        assert parsed["contract_date"] == tm["expected_date"], f"Date mismatch: {parsed['contract_date']} != {tm['expected_date']}"
        assert parsed["device_name"] == tm["expected_device"], f"Device mismatch: {parsed['device_name']} != {tm['expected_device']}"
        if tm["expected_name"]:
            assert parsed["customer_name"] == tm["expected_name"], f"Name mismatch: {parsed['customer_name']} != {tm['expected_name']}"
    print(f"[OK] 2. Parser {len(test_messages)} ta xabar namunasini 100% aniqlik bilan o'qidi.")

    # 3. Add to Database
    chat_id = -5411482257
    chat_title = "Ishonch uchun"
    await db.register_group(chat_id, chat_title, report_time="21:30")

    for idx, tm in enumerate(test_messages, 1):
        parsed = parse_contract_message(tm["raw"])
        contract = Contract(
            id=None,
            telegram_message_id=100 + idx,
            chat_id=chat_id,
            chat_title=chat_title,
            sender_id=500 + idx,
            sender_username=f"seller_{idx}",
            sender_name=f"Sotuvchi {idx}",
            customer_name=parsed.get("customer_name"),
            customer_phone=parsed.get("customer_phone"),
            device_name=parsed["device_name"],
            amount=parsed["amount"],
            contract_date=parsed["contract_date"],
            photo_id=f"photo_{idx}",
            raw_text=tm["raw"]
        )
        is_new, cid = await db.add_or_update_contract(contract)
        assert is_new is True
        assert cid > 0
    print("[OK] 3. Shartnomalar DB ga muvaffaqiyatli saqlandi.")

    # 4. Test Daily Report for 2026-08-19
    summary_19, report_txt_19 = await get_daily_report(db, target_date="2026-08-19", chat_id=chat_id)
    assert summary_19.total_contracts == 2, f"Expected 2 contracts on 19.08, got {summary_19.total_contracts}"
    assert summary_19.total_amount == 4600000 + 3400000, f"Expected 8000000, got {summary_19.total_amount}"
    assert len(summary_19.device_stats) == 2
    print(f"[OK] 4. Kunlik hisobot (19.08.2026) to'g'ri hisoblandi:\n{report_txt_19}\n")

    # 5. Test Monthly Report for August 2026
    summary_aug, report_txt_aug = await get_monthly_report(db, year=2026, month=8, chat_id=chat_id)
    assert summary_aug.total_contracts == 4
    expected_total_aug = 4600000 + 3400000 + 1000000 + 2960000
    assert summary_aug.total_amount == expected_total_aug, f"Total mismatch: {summary_aug.total_amount} != {expected_total_aug}"
    print(f"[OK] 5. Oylik hisobot to'g'ri hisoblandi (Jami: {summary_aug.total_amount:,} so'm)")

    # 6. Test Excel Export
    all_contracts = await db.get_all_contracts()
    excel_stream = generate_contracts_excel(all_contracts, title="Sinov Hisoboti")
    excel_bytes = excel_stream.getvalue()
    assert len(excel_bytes) > 1000, "Excel file is too small or corrupt"
    print(f"[OK] 6. Excel fayl muvaffaqiyatli generatsiya qilindi ({len(excel_bytes)} bayt).")

    # 7. Test JSON History Importer with Positive Chat ID (Telegram Desktop Export)
    sample_json_data = {
        "name": "Ishonch uchun",
        "type": "supergroup",
        "id": 5411482257,
        "messages": [
            {
                "id": 201,
                "type": "message",
                "date": "2026-07-15T14:20:00",
                "from": "Admin User",
                "from_id": "user777",
                "text": "Toshmatov Ali\n+998901234567\nRedmi Note 13 Pro\n2.500.000\n15.07.2026"
            },
            {
                "id": 202,
                "type": "message",
                "date": "2026-07-16T16:00:00",
                "from": "Admin User",
                "from_id": "user777",
                "text": "Salom hammaga bugungi ishlar qalay"
            },
            {
                "id": 203,
                "type": "message",
                "date": "2026-06-10T11:00:00",
                "from": "Sotuvchi 2",
                "from_id": "user888",
                "text": "Eshmatov Vali\n+998935554433\nSamsung Galaxy S24 Ultra\n14.200.000\n10.06.2026"
            }
        ]
    }
    import_res = await import_telegram_json(db, json.dumps(sample_json_data))
    assert import_res["imported_contracts"] == 2
    assert import_res["skipped_messages"] == 1
    print(f"[OK] 7. JSON tarix importi (Musbat ID normalizatsiyasi bilan) muvaffaqiyatli ishladi.")

    # 8. Test Multi-Group Admin Isolation
    group2_id = -1002217798104
    await db.register_group(group2_id, "Daily routine", report_time="20:00")
    admin2_id = 998877
    await db.register_group_admin(group2_id, admin2_id, "Ergashev Ikromjon", "Ergashev_Ikromjon")

    admin2_groups = await db.get_user_managed_groups(admin2_id, is_super_admin=False)
    assert len(admin2_groups) == 1
    assert admin2_groups[0]["chat_id"] == group2_id

    summary_admin2, _ = await get_monthly_report(db, year=2026, month=8, chat_id=admin2_groups[0]["chat_id"])
    assert summary_admin2.total_contracts == 0, f"Admin 2 should see 0 contracts in Daily routine, got {summary_admin2.total_contracts}"
    print(f"[OK] 8. Guruh admini izolyatsiyasi to'g'ri ishladi: Admin2 boshqa guruh shartnomalarini ko'ra olmaydi.")

    # 9. Test Dynamic Per-Group Report Time Scheduler Filtering
    g_2000 = await db.get_groups_by_report_time("20:00")
    assert len(g_2000) == 1 and g_2000[0]["chat_title"] == "Daily routine"

    g_2130 = await db.get_groups_by_report_time("21:30")
    assert len(g_2130) == 1 and g_2130[0]["chat_title"] == "Ishonch uchun"

    await db.update_group_settings(group2_id, report_time="22:30")
    g_2230 = await db.get_groups_by_report_time("22:30")
    assert len(g_2230) == 1 and g_2230[0]["chat_id"] == group2_id
    print(f"[OK] 9. Har bir guruh uchun moslashuvchan avto-hisobot vaqti va dinamik filterlash to'g'ri ishladi.")

    # 10. Test Overall Stats
    overall = await db.get_db_overall_summary()
    assert overall["total_contracts"] == 6
    assert overall["total_groups"] == 2
    print(f"[OK] 10. Umumiy statistika: Jami {overall['total_contracts']} ta shartnoma, {overall['total_amount']:,} so'm, {overall['total_groups']} ta guruh.")

    # Cleanup test DB
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)

    print("="*60)
    print("BARCHA INTEGRATION VA FUNKSIONAL TESTLAR 100% MUVAFFAQISHLI O'TDI!")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(run_tests())
