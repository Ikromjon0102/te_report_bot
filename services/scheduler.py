import logging
from typing import Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
import pytz

from database.db import Database
from services.report_service import get_daily_report
import config

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=pytz.timezone(config.TIMEZONE))

async def send_daily_auto_reports(bot: Bot, db: Database):
    """
    Cron job function that fires every day at configured time (e.g. 22:00 Tashkent time).
    Sends the daily report to each active group and to bot administrators.
    """
    logger.info("Executing daily automated reports job...")
    
    try:
        active_groups = await db.get_active_groups()
        
        # 1. Send report to each registered group
        for g in active_groups:
            chat_id = g['chat_id']
            chat_title = g.get('chat_title', '')
            try:
                summary, report_text = await get_daily_report(db, chat_id=chat_id, chat_title=chat_title)
                
                header_msg = "🔔 <b>KUNLIK AVTOMATIK HISOBOT (22:00)</b>\n\n" + report_text
                await bot.send_message(
                    chat_id=chat_id,
                    text=header_msg,
                    parse_mode="HTML"
                )
                logger.info(f"Daily report sent successfully to group {chat_title} ({chat_id})")
            except Exception as ge:
                logger.warning(f"Could not send report to group {chat_id}: {ge}")

        # 2. Send overall total report to bot admins
        if config.ADMIN_IDS:
            summary, admin_report_text = await get_daily_report(db, chat_title="Barcha guruhlar jami")
            admin_msg = "🔔 <b>KUNLIK UMUMIY SAVDO HISOBOTI (ADMIN UCHUN)</b>\n\n" + admin_report_text
            for admin_id in config.ADMIN_IDS:
                try:
                    await bot.send_message(
                        chat_id=admin_id,
                        text=admin_msg,
                        parse_mode="HTML"
                    )
                except Exception as ae:
                    logger.warning(f"Could not send report to admin {admin_id}: {ae}")

    except Exception as e:
        logger.error(f"Error in send_daily_auto_reports: {e}", exc_info=True)

def setup_scheduler(bot: Bot, db: Database, report_time: str = config.DEFAULT_REPORT_TIME):
    """Configures and starts the AsyncIOScheduler."""
    try:
        hour, minute = map(int, report_time.split(':'))
    except Exception:
        hour, minute = 22, 0

    # Remove existing job if any
    if scheduler.get_job('daily_report_job'):
        scheduler.remove_job('daily_report_job')

    scheduler.add_job(
        send_daily_auto_reports,
        'cron',
        hour=hour,
        minute=minute,
        args=[bot, db],
        id='daily_report_job',
        replace_existing=True
    )
    
    if not scheduler.running:
        scheduler.start()
        logger.info(f"Scheduler started with daily report time: {hour:02d}:{minute:02d} ({config.TIMEZONE})")
    else:
        logger.info(f"Scheduler updated with new report time: {hour:02d}:{minute:02d} ({config.TIMEZONE})")

def update_schedule_time(bot: Bot, db: Database, new_time: str):
    setup_scheduler(bot, db, new_time)
