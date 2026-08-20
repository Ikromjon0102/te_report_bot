import logging
import sys
from telegram import BotCommand
from telegram.ext import ApplicationBuilder

import config
from database.db import Database
from handlers import get_group_tracker_handlers, get_admin_handlers, get_reports_handlers
from services.scheduler import setup_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

async def set_bot_commands(application):
    commands = [
        BotCommand(command="menu", description="📱 Boshqaruv menyusi"),
        BotCommand(command="bugun", description="📊 Bugungi savdo hisoboti"),
        BotCommand(command="kecha", description="📅 Kechagi savdo hisoboti"),
        BotCommand(command="haftalik", description="📆 Oxirgi 7 kunlik hisobot"),
        BotCommand(command="oylik", description="🗓 Joriy oy hisoboti"),
        BotCommand(command="yillik", description="📈 Joriy yil hisoboti"),
        BotCommand(command="excel", description="📥 Excel formatida yuklash"),
        BotCommand(command="statistika", description="📊 Umumiy baza statistikasi"),
        BotCommand(command="help", description="📖 Botdan foydalanish qo'llanmasi")
    ]
    try:
        await application.bot.set_my_commands(commands)
        logger.info("Bot commands successfully registered.")
    except Exception as e:
        logger.warning(f"Failed to set bot commands: {e}")

async def post_init(application):
    logger.info("Initializing database and background scheduler...")
    db = Database(config.DATABASE_PATH)
    await db.init_db()
    application.bot_data["db"] = db

    await set_bot_commands(application)
    setup_scheduler(application.bot, db, config.DEFAULT_REPORT_TIME)

    if config.ADMIN_IDS:
        for admin_id in config.ADMIN_IDS:
            try:
                await application.bot.send_message(
                    chat_id=admin_id,
                    text="🚀 <b>Shartnoma va Savdo Hisoboti Boti muvaffaqiyatli ishga tushdi!</b>\n\nBoshqarish uchun /menu buyrug'ini bosing.",
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.debug(f"Could not notify admin {admin_id}: {e}")

def main():
    if not config.BOT_TOKEN or config.BOT_TOKEN == "your_bot_token_here":
        logger.error("BOT_TOKEN is not configured! Please check your .env file.")
        return

    logger.info("Starting Debit & Sales Report Telegram Bot...")

    application = ApplicationBuilder().token(config.BOT_TOKEN).post_init(post_init).build()

    for h in get_admin_handlers():
        application.add_handler(h)

    for h in get_reports_handlers():
        application.add_handler(h)

    for h in get_group_tracker_handlers():
        application.add_handler(h)

    logger.info("Bot is now listening for messages...")
    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot execution terminated by user.")
