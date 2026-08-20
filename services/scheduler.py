import logging
from datetime import datetime
from typing import Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import pytz

from database.db import Database
from services.report_service import get_daily_report
import config

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=pytz.timezone(config.TIMEZONE))

async def send_daily_auto_reports(bot, db: Database):
    """
    Cron job function that fires every minute.
    Checks which active groups are scheduled for the current HH:MM time and sends their daily reports.
    """
    tz = pytz.timezone(config.TIMEZONE)
    current_time = datetime.now(tz).strftime("%H:%M")

    try:
        groups_to_notify = await db.get_groups_by_report_time(current_time)
        if not groups_to_notify:
            return

        logger.info(f"Executing daily auto-report for {len(groups_to_notify)} group(s) scheduled at {current_time}...")
        for g in groups_to_notify:
            chat_id = g['chat_id']
            chat_title = g.get('chat_title', '')
            try:
                summary, report_text = await get_daily_report(db, chat_id=chat_id, chat_title=chat_title)
                
                header_msg = f"🔔 <b>KUNLIK AVTOMATIK HISOBOT ({current_time})</b>\n\n" + report_text
                await bot.send_message(
                    chat_id=chat_id,
                    text=header_msg,
                    parse_mode="HTML"
                )
                logger.info(f"Daily report sent successfully to group '{chat_title}' ({chat_id}) at {current_time}")
            except Exception as ge:
                logger.warning(f"Could not send report to group {chat_id}: {ge}")

        # Send overall daily summary to SuperAdmin if current_time is default 22:00
        if current_time == config.DEFAULT_REPORT_TIME and config.ADMIN_IDS:
            summary, admin_report_text = await get_daily_report(db, chat_title="Barcha guruhlar jami")
            admin_msg = "🔔 <b>KUNLIK UMUMIY SAVDO HISOBOTI (SUPERADMIN UCHUN)</b>\n\n" + admin_report_text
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

def setup_scheduler(bot, db: Database, report_time: str = config.DEFAULT_REPORT_TIME):
    """Configures and starts the AsyncIOScheduler running every minute."""
    if scheduler.get_job('daily_report_job'):
        scheduler.remove_job('daily_report_job')

    scheduler.add_job(
        send_daily_auto_reports,
        'cron',
        minute='*',
        args=[bot, db],
        id='daily_report_job',
        replace_existing=True
    )
    
    if not scheduler.running:
        scheduler.start()
        logger.info(f"Dynamic Minute Scheduler started ({config.TIMEZONE})")
    else:
        logger.info(f"Dynamic Minute Scheduler updated ({config.TIMEZONE})")

def update_schedule_time(bot, db: Database, new_time: str):
    setup_scheduler(bot, db, new_time)
