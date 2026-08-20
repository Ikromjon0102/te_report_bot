import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

BOT_TOKEN = os.getenv('BOT_TOKEN', '8786412171:AAG4ix4e2jCYk7aHQIUZ4Hy7dUAhiKLL44c')

# Parse admin IDs from comma separated string
ADMIN_IDS_RAW = os.getenv('ADMIN_IDS', '')
ADMIN_IDS = [int(x.strip()) for x in ADMIN_IDS_RAW.split(',') if x.strip().isdigit()]

DEFAULT_REPORT_TIME = os.getenv('DEFAULT_REPORT_TIME', '22:00')
TIMEZONE = os.getenv('TIMEZONE', 'Asia/Tashkent')
DATABASE_PATH = str(BASE_DIR / os.getenv('DATABASE_PATH', 'bot_database.sqlite3'))

# Whether to add reaction emoji to valid contract messages in groups
AUTO_REACTION = os.getenv('AUTO_REACTION', 'true').lower() in ('true', '1', 'yes')

# Whether to reply with confirmation text in groups
NOTIFY_CONFIRMATION = os.getenv('NOTIFY_CONFIRMATION', 'false').lower() in ('true', '1', 'yes')
