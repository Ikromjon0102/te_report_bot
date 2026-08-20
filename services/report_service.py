from typing import Optional, Tuple
from datetime import datetime, timedelta
import calendar
import pytz

from database.db import Database
from database.models import ReportSummary
from utils.formatters import format_report_text

def get_current_tashkent_time() -> datetime:
    tz = pytz.timezone('Asia/Tashkent')
    return datetime.now(tz)

async def get_daily_report(
    db: Database,
    target_date: Optional[str] = None,
    chat_id: Optional[int] = None,
    chat_title: Optional[str] = None
) -> Tuple[ReportSummary, str]:
    if not target_date:
        target_date = get_current_tashkent_time().strftime('%Y-%m-%d')
    
    summary = await db.get_stats_by_period(
        start_date=target_date,
        end_date=target_date,
        chat_id=chat_id,
        period_title="Kunlik Savdo Hisoboti"
    )
    formatted_text = format_report_text(summary, chat_title=chat_title)
    return summary, formatted_text

async def get_yesterday_report(
    db: Database,
    chat_id: Optional[int] = None,
    chat_title: Optional[str] = None
) -> Tuple[ReportSummary, str]:
    yesterday = (get_current_tashkent_time() - timedelta(days=1)).strftime('%Y-%m-%d')
    summary = await db.get_stats_by_period(
        start_date=yesterday,
        end_date=yesterday,
        chat_id=chat_id,
        period_title="Kechagi Savdo Hisoboti"
    )
    formatted_text = format_report_text(summary, chat_title=chat_title)
    return summary, formatted_text

async def get_weekly_report(
    db: Database,
    chat_id: Optional[int] = None,
    chat_title: Optional[str] = None
) -> Tuple[ReportSummary, str]:
    today = get_current_tashkent_time()
    # Last 7 days
    start_date = (today - timedelta(days=6)).strftime('%Y-%m-%d')
    end_date = today.strftime('%Y-%m-%d')

    summary = await db.get_stats_by_period(
        start_date=start_date,
        end_date=end_date,
        chat_id=chat_id,
        period_title="Haftalik Savdo Hisoboti"
    )
    formatted_text = format_report_text(summary, chat_title=chat_title)
    return summary, formatted_text

async def get_monthly_report(
    db: Database,
    year: Optional[int] = None,
    month: Optional[int] = None,
    chat_id: Optional[int] = None,
    chat_title: Optional[str] = None
) -> Tuple[ReportSummary, str]:
    today = get_current_tashkent_time()
    if year is None:
        year = today.year
    if month is None:
        month = today.month

    _, last_day = calendar.monthrange(year, month)
    start_date = f"{year:04d}-{month:02d}-01"
    end_date = f"{year:04d}-{month:02d}-{last_day:02d}"

    month_names_uz = {
        1: "Yanvar", 2: "Fevral", 3: "Mart", 4: "Aprel", 5: "May", 6: "Iyun",
        7: "Iyul", 8: "Avgust", 9: "Sentabr", 10: "Oktabr", 11: "Noyabr", 12: "Dekabr"
    }
    month_name = month_names_uz.get(month, f"{month:02d}-oy")

    summary = await db.get_stats_by_period(
        start_date=start_date,
        end_date=end_date,
        chat_id=chat_id,
        period_title=f"{month_name} Oyi Savdo Hisoboti"
    )
    formatted_text = format_report_text(summary, chat_title=chat_title)
    return summary, formatted_text

async def get_yearly_report(
    db: Database,
    year: Optional[int] = None,
    chat_id: Optional[int] = None,
    chat_title: Optional[str] = None
) -> Tuple[ReportSummary, str]:
    today = get_current_tashkent_time()
    if year is None:
        year = today.year

    start_date = f"{year:04d}-01-01"
    end_date = f"{year:04d}-12-31"

    summary = await db.get_stats_by_period(
        start_date=start_date,
        end_date=end_date,
        chat_id=chat_id,
        period_title=f"{year}-Yil Savdo Hisoboti"
    )
    formatted_text = format_report_text(summary, chat_title=chat_title)
    return summary, formatted_text

async def get_custom_range_report(
    db: Database,
    start_date: str,
    end_date: str,
    chat_id: Optional[int] = None,
    chat_title: Optional[str] = None
) -> Tuple[ReportSummary, str]:
    summary = await db.get_stats_by_period(
        start_date=start_date,
        end_date=end_date,
        chat_id=chat_id,
        period_title="Davriy Savdo Hisoboti"
    )
    formatted_text = format_report_text(summary, chat_title=chat_title)
    return summary, formatted_text
