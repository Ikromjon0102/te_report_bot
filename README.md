# 🤖 Shartnoma va Savdo Hisoboti Boti

Telegram guruhlarda telefon va qurilma muddatli to'lov shartnomalarini avtomatik ajratib oluvchi, saqlovchi va kunlik/oylik savdo hisobotlarini hamda Excel fayllarni shakllantiruvchi bot.

---

## 🚀 Serverga Deploy qilish (Deploy Instructions)

### Option 1: Docker / Docker Compose (Tavsiya etiladi ⚡️)

1. Serverga (Linux VPS) kiring va loyihani yuklab oling:
```bash
git clone -b home_version https://github.com/Ikromjon0102/te_report_bot.git
cd te_report_bot
```

2. `.env` faylini yarating va bot tokeningizni kiriting:
```bash
cp .env.example .env
nano .env
```

3. Docker container-ni ishga tushiring:
```bash
docker compose up -d --build
```

---

### Option 2: Linux Systemd Servis (Ubuntu / Debian VPS)

1. Loyihani yuklab oling va virtual muhit yarating:
```bash
cd /var/www
git clone -b home_version https://github.com/Ikromjon0102/te_report_bot.git
cd te_report_bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. `.env` faylini sozlang:
```bash
cp .env.example .env
nano .env
```

3. Systemd servisini o'rnating va ishga tushiring:
```bash
cp te_report_bot.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable te_report_bot
systemctl start te_report_bot
```

4. Bot holatini va loglarini tekshirish:
```bash
systemctl status te_report_bot
journalctl -u te_report_bot -f
```

---

## 🛠 Texnologiyalar
- **Python 3.12**
- **python-telegram-bot** (v22.8 pure python)
- **aiosqlite** (SQLite asinxron ma'lumotlar bazasi)
- **APScheduler** (Soat 22:00 da avto-hisobotlar)
- **openpyxl** (Excel hisobotlar generatori)
