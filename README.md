# 🤖 Shartnoma va Savdo Hisoboti Telegram Boti (Debit & Sales Report Bot)

Do'kon xodimlari bo'lib to'lashga (nasiya / kredit / muddatli to'lov) telefon va boshqa qurilmalar sotilganda Telegram guruhiga tashlab boradigan shartnomalarni **avtomatik tahlil qilib, bazaga yozuvchi** va belgilangan vaqtda (har kuni 22:00 da) hamda talab bo'yicha **kunlik, haftalik, oylik, yillik va Excel hisobotlar** taqdim etuvchi professional Telegram bot.

---

## 🌟 Asosiy Imkoniyatlar

1. **⚡️ Avtomatik Shartnoma Tutuvchi (Group Tracker):**
   - Guruhga tashlangan rasm tagidagi izoh (caption) yoki oddiy matnli xabarni bir zumda o'qiydi.
   - **Mijoz ismi**, **Telefon raqami**, **Qurilma modeli**, **Summa** va **Sana**ni xatolarsiz ajratib oladi.
   - Xabarga `✍️` yoki `👍` reaktsiyasi qo'yadi va SQLite ma'lumotlar bazasiga yozadi.
   - Xodim xabarni tahrirlasa (edit qilsa), bazadagi ma'lumot ham avtomatik yangilanadi.

2. **⏰ Avtomatik Kunlik Hisobot (Har kuni soat 22:00 da):**
   - APScheduler rejalashtiruvchisi Toshkent vaqti (`Asia/Tashkent`) bo'yicha har kuni soat 22:00 da guruhga va adminlarga to'liq kunlik savdo hisobotini yuboradi:
     - Nechta shartnoma tuzildi
     - Umumiy tushum / savdo summasi
     - O'rtacha bitta shartnoma summasi
     - Qanday qurilmalar qanchadan sotildi (qurilmalar kesimida)
     - Qaysi xodim qancha sotdi (sotuvchilar kesimida)

3. **📊 Davriy Hisobotlar va Boshqaruv Menyusi:**
   - `Bugun` — Bugungi hisobot
   - `Kecha` — Kechagi hisobot
   - `Haftalik` — Oxirgi 7 kunlik hisobot
   - `Oylik` — Joriy oy hisoboti
   - `Yillik` — Joriy yil hisoboti
   - `Statistika` — Umumiy baza statistikasi

4. **📥 Excel (.xlsx) Formatida Eksport:**
   - Barcha yoki oraliq shartnomalarni chiroyli stillar, avto-kenglik, formulalar va to'liq jadvalli `.xlsx` fayl ko'rinishida yuklab beradi.

5. **🔄 O'tgan 5-6 Oylik Tarixni Bazaga Yuklash (JSON Import & UserBot):**
   - Telegram Desktop orqali guruh tarixini JSON eksport qilib, botga fayl sifatida yuborsangiz, bot bir necha soniyada barcha eski shartnomalarni bazaga qo'shib chiqadi.
   - Shuningdek, Telethon orqali avtomatik skanerlash skripti (`sync_history.py`) ham mavjud.

---

## 📁 Loyiha Tuzilishi

```
debit_report_bot/
├── bot.py                  # Botni ishga tushirish (Asosiy kirish nuqtasi)
├── config.py               # Sozlamalar va konfiguratsiya
├── requirements.txt        # Python kutubxonalari
├── .env                    # Bot tokeni va muhit o'zgaruvchilari
├── import_json.py          # Terminal orqali JSON tarixini import qilish skripti
├── sync_history.py         # Telethon orqali guruh tarixini avto-import qilish skripti
├── test_suite.py           # To'liq integratsion va funksional testlar
├── database/
│   ├── __init__.py
│   ├── db.py               # SQLite asinxron bazasi va CRUD operatsiyalar
│   └── models.py           # Shartnomalar va statistika modellari
├── services/
│   ├── __init__.py
│   ├── parser.py           # Aqlli xabar tahlilchisi (Parser)
│   ├── report_service.py   # Kunlik, haftalik, oylik hisobot kalkulyatori
│   ├── excel_service.py    # Professional Excel hisobot generatori
│   ├── importer.py         # JSON chat tarixini yuklovchi xizmat
│   └── scheduler.py        # Avtomatik 22:00 hisobot rejalashtiruvchisi
├── handlers/
│   ├── __init__.py
│   ├── group_tracker.py    # Guruhdagi yangi shartnomalarni tutuvchi handler
│   ├── admin.py            # Bot boshqaruv paneli va JSON qabul qilish
│   └── reports.py          # Qo'lda hisobot so'rash va Excel yuklash
└── utils/
    ├── __init__.py
    └── formatters.py       # Summa, sana va matnlarni chiroyli formatlash
```

---

## 🚀 O'rnatish va Ishga Tushirish

### 1. Loyihani sozlash:
Agar virtual muhit yaratilmagan bo'lsa:
```bash
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 2. `.env` faylini tekshirish:
`.env` faylida bot tokeni ko'rsatilgan:
```env
BOT_TOKEN=8786412171:AAG4ix4e2jCYk7aHQIUZ4Hy7dUAhiKLL44c
ADMIN_IDS=
DEFAULT_REPORT_TIME=22:00
TIMEZONE=Asia/Tashkent
DATABASE_PATH=bot_database.sqlite3
AUTO_REACTION=true
NOTIFY_CONFIRMATION=false
```

### 3. Botni ishga tushirish:
```bash
.\venv\Scripts\python.exe bot.py
```

---

## 👥 Botni Guruhga Ulash va Foydalanish

1. Botni do'kon xodimlari bo'lgan Telegram guruhga qo'shing.
2. Botga **Admin** huquqini bering (xabarlarni o'qiy olishi uchun).
3. Xodimlar har bir sotilgan mahsulot rasmi tagiga (yoki oddiy xabar qilib) shartnoma ma'lumotlarini tashlaydi.

### Namuna xabarlar:
**1-namuna:**
```
Xalikov Olimjon
+998941747431
Iphone 13pro
4.600.000
19.08.2026
```

**2-namuna:**
```
+998704736939
Samsung A57
3.400.000
19.08.2026
```

**3-namuna:**
```
Mirjalolova Malika
+998990113115
Iphone 13 pro max
1.000.000
18.08.2026
```

Bot ushbu xabarlarni avtomatik taniydi, shartnomani bazaga saqlaydi va xabarga `✍️` reaktsiyasini qoldiradi!

---

## 🔄 O'tgan 5-6 Oylik Tarixni Bazaga Import Qilish

### 1-usul (Eng tez va oson):
1. Kompyuterda **Telegram Desktop** orqali do'kon guruhiga kiring.
2. Yuqoridagi 3 ta nuqta (`⋮`) ustiga bosing -> **"Export chat history"**.
3. Format sifatida **"Machine-readable JSON"** ni tanlang va **Export** tugmasini bosing (`result.json` fayl hosil bo'ladi).
4. Hosil bo'lgan `result.json` faylini to'g'ridan-to'g'ri botning shaxsiy chatiga (Private Chat) yuboring.
5. Bot bir necha soniyada barcha o'tgan oylardagi shartnomalarni bazaga yozib, hisobot beradi!

Yoki terminal orqali:
```bash
.\venv\Scripts\python.exe import_json.py result.json
```

---

## 🕹 Bot Buyruqlari

| Buyruq | Tavsif |
|---|---|
| `/menu` | Asosiy interaktiv boshqaruv menyusi |
| `/bugun` | Bugungi kunlik savdo hisoboti |
| `/kecha` | Kechagi savdo hisoboti |
| `/haftalik` | Oxirgi 7 kunlik hisobot |
| `/oylik` | Joriy oy hisoboti |
| `/yillik` | Joriy yil hisoboti |
| `/excel` | Barcha shartnomalarni Excel fayl qilib yuklab olish |
| `/statistika` | Umumiy baza statistikasi |
| `/groups` | Ulangan guruhlar ro'yxati |
| `/help` | Foydalanish bo'yicha qo'llanma |

---

## 🧪 Testlarni Ishga Tushirish

Barcha modullar, parser, hisobotlar va Excel generatsiyasini tekshirish uchun:
```bash
.\venv\Scripts\python.exe test_suite.py
```
