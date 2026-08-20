import io
from datetime import datetime
from aiogram import Router, F, Bot
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    BufferedInputFile
)
from aiogram.filters import Command

from database.db import Database
from services.report_service import (
    get_daily_report, get_yesterday_report, get_weekly_report,
    get_monthly_report, get_yearly_report, get_custom_range_report
)
from services.excel_service import create_excel_report
from utils.formatters import format_currency

router = Router(name="reports")

def get_report_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 Bugun", callback_data="rep_today"),
                InlineKeyboardButton(text="📅 Kecha", callback_data="rep_yesterday")
            ],
            [
                InlineKeyboardButton(text="📆 Haftalik (7 kun)", callback_data="rep_week"),
                InlineKeyboardButton(text="🗓 Shu oy", callback_data="rep_month")
            ],
            [
                InlineKeyboardButton(text="📈 Shu yil", callback_data="rep_year"),
                InlineKeyboardButton(text="📥 Excel yuklash", callback_data="rep_excel")
            ]
        ]
    )

@router.message(Command("bugun", "hisobot"))
async def cmd_today_report(message: Message, db: Database):
    chat_id = message.chat.id if message.chat.type in ("group", "supergroup") else None
    chat_title = message.chat.title if chat_id else None
    
    summary, text = await get_daily_report(db, chat_id=chat_id, chat_title=chat_title)
    await message.reply(text, parse_mode="HTML", reply_markup=get_report_keyboard())

@router.message(Command("kecha"))
async def cmd_yesterday_report(message: Message, db: Database):
    chat_id = message.chat.id if message.chat.type in ("group", "supergroup") else None
    chat_title = message.chat.title if chat_id else None
    
    summary, text = await get_yesterday_report(db, chat_id=chat_id, chat_title=chat_title)
    await message.reply(text, parse_mode="HTML", reply_markup=get_report_keyboard())

@router.message(Command("haftalik"))
async def cmd_weekly_report(message: Message, db: Database):
    chat_id = message.chat.id if message.chat.type in ("group", "supergroup") else None
    chat_title = message.chat.title if chat_id else None
    
    summary, text = await get_weekly_report(db, chat_id=chat_id, chat_title=chat_title)
    await message.reply(text, parse_mode="HTML", reply_markup=get_report_keyboard())

@router.message(Command("oylik"))
async def cmd_monthly_report(message: Message, db: Database):
    chat_id = message.chat.id if message.chat.type in ("group", "supergroup") else None
    chat_title = message.chat.title if chat_id else None
    
    summary, text = await get_monthly_report(db, chat_id=chat_id, chat_title=chat_title)
    await message.reply(text, parse_mode="HTML", reply_markup=get_report_keyboard())

@router.message(Command("yillik"))
async def cmd_yearly_report(message: Message, db: Database):
    chat_id = message.chat.id if message.chat.type in ("group", "supergroup") else None
    chat_title = message.chat.title if chat_id else None
    
    summary, text = await get_yearly_report(db, chat_id=chat_id, chat_title=chat_title)
    await message.reply(text, parse_mode="HTML", reply_markup=get_report_keyboard())

@router.message(Command("excel"))
async def cmd_export_excel(message: Message, db: Database):
    chat_id = message.chat.id if message.chat.type in ("group", "supergroup") else None
    wait_msg = await message.reply("⏳ Excel fayl tayyorlanmoqda...")
    
    excel_stream = await create_excel_report(db, chat_id=chat_id, title="Barcha Shartnomalar Hisoboti")
    file_bytes = excel_stream.getvalue()
    
    filename = f"shartnomalar_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    doc = BufferedInputFile(file_bytes, filename=filename)
    
    await message.reply_document(
        document=doc,
        caption="📊 <b>Barcha shartnomalar bo'yicha Excel hisoboti</b>",
        parse_mode="HTML"
    )
    try:
        await wait_msg.delete()
    except Exception:
        pass

# Callbacks
@router.callback_query(F.data == "rep_today")
async def cb_today_report(callback: CallbackQuery, db: Database):
    chat_id = callback.message.chat.id if callback.message.chat.type in ("group", "supergroup") else None
    chat_title = callback.message.chat.title if chat_id else None
    
    summary, text = await get_daily_report(db, chat_id=chat_id, chat_title=chat_title)
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    await callback.answer()

@router.callback_query(F.data == "rep_yesterday")
async def cb_yesterday_report(callback: CallbackQuery, db: Database):
    chat_id = callback.message.chat.id if callback.message.chat.type in ("group", "supergroup") else None
    chat_title = callback.message.chat.title if chat_id else None
    
    summary, text = await get_yesterday_report(db, chat_id=chat_id, chat_title=chat_title)
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    await callback.answer()

@router.callback_query(F.data == "rep_week")
async def cb_weekly_report(callback: CallbackQuery, db: Database):
    chat_id = callback.message.chat.id if callback.message.chat.type in ("group", "supergroup") else None
    chat_title = callback.message.chat.title if chat_id else None
    
    summary, text = await get_weekly_report(db, chat_id=chat_id, chat_title=chat_title)
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    await callback.answer()

@router.callback_query(F.data == "rep_month")
async def cb_monthly_report(callback: CallbackQuery, db: Database):
    chat_id = callback.message.chat.id if callback.message.chat.type in ("group", "supergroup") else None
    chat_title = callback.message.chat.title if chat_id else None
    
    summary, text = await get_monthly_report(db, chat_id=chat_id, chat_title=chat_title)
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    await callback.answer()

@router.callback_query(F.data == "rep_year")
async def cb_yearly_report(callback: CallbackQuery, db: Database):
    chat_id = callback.message.chat.id if callback.message.chat.type in ("group", "supergroup") else None
    chat_title = callback.message.chat.title if chat_id else None
    
    summary, text = await get_yearly_report(db, chat_id=chat_id, chat_title=chat_title)
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=get_report_keyboard())
    await callback.answer()

@router.callback_query(F.data == "rep_excel")
async def cb_excel_report(callback: CallbackQuery, db: Database):
    chat_id = callback.message.chat.id if callback.message.chat.type in ("group", "supergroup") else None
    await callback.answer("Excel fayl tayyorlanmoqda...")
    
    excel_stream = await create_excel_report(db, chat_id=chat_id, title="Shartnomalar Hisoboti")
    file_bytes = excel_stream.getvalue()
    
    filename = f"shartnomalar_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    doc = BufferedInputFile(file_bytes, filename=filename)
    
    await callback.message.answer_document(
        document=doc,
        caption="📊 <b>Shartnomalar bo'yicha to'liq Excel hisoboti</b>",
        parse_mode="HTML"
    )
