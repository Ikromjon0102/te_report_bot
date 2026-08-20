import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand, BotCommandScopeDefault

import config
from database.db import Database
from handlers import group_tracker_router, reports_router, admin_router
from services.scheduler import setup_scheduler, scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

async def set_bot_commands(bot: Bot):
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
        await bot.set_my_commands(commands, scope=BotCommandScopeDefault())
        logger.info("Bot commands successfully registered.")
    except Exception as e:
        logger.warning(f"Failed to set bot commands: {e}")

async def main():
    if not config.BOT_TOKEN or config.BOT_TOKEN == "your_bot_token_here":
        logger.error("BOT_TOKEN is not configured! Please check your .env file.")
        return

    logger.info("Starting Debit & Sales Report Telegram Bot...")

    # Initialize Database
    db = Database(config.DATABASE_PATH)
    await db.init_db()

    # Initialize Bot & Dispatcher
    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    # Dependency injection for handlers
    dp["db"] = db
    dp["bot"] = bot

    # Register routers
    dp.include_router(admin_router)
    dp.include_router(reports_router)
    dp.include_router(group_tracker_router)

    # Set commands menu in Telegram
    await set_bot_commands(bot)

    # Setup automatic daily reports scheduler (22:00 default)
    setup_scheduler(bot, db, config.DEFAULT_REPORT_TIME)

    # Send startup message to admins
    if config.ADMIN_IDS:
        for admin_id in config.ADMIN_IDS:
            try:
                await bot.send_message(
                    chat_id=admin_id,
                    text="🚀 <b>Shartnoma va Savdo Hisoboti Boti muvaffaqiyatli ishga tushdi!</b>\n\nBoshqarish uchun /menu buyrug'ini bosing.",
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.debug(f"Could not notify admin {admin_id}: {e}")

    try:
        logger.info("Bot is now listening for messages...")
        # Drop pending updates to avoid backlog conflicts on startup
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)
        await bot.session.close()
        logger.info("Bot stopped.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot execution terminated by user.")
