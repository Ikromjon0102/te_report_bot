import io
from datetime import datetime
from typing import Optional, Tuple
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler, filters

from database.db import Database
from services.report_service import (
    get_daily_report, get_yesterday_report, get_weekly_report,
    get_monthly_report, get_yearly_report, get_custom_range_report
)
from services.excel_service import create_excel_report
import config

def is_user_super_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS if config.ADMIN_IDS else True

async def resolve_target_chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Tuple[Optional[int], Optional[str]]:
    """
    Resolves the target chat_id and title for report query based on context:
    - In group chat: returns that group's chat_id and title.
    - In private chat: checks user's managed groups and user_data selection.
    """
    db: Database = context.bot_data["db"]
    msg = update.effective_message
    user = update.effective_user
    user_id = user.id if user else 0

    # 1. Group Chat
    if msg and msg.chat and msg.chat.type in ("group", "supergroup"):
        return msg.chat_id, msg.chat.title

    # 2. Private Chat
    is_super = is_user_super_admin(user_id)
    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)

    selected_chat_id = context.user_data.get("selected_chat_id")

    if selected_chat_id == "all" and is_super:
        return None, "Barcha guruhlar jami"
    elif isinstance(selected_chat_id, int):
        for g in managed_groups:
            if g["chat_id"] == selected_chat_id:
                return g["chat_id"], g["chat_title"]

    if len(managed_groups) == 1:
        return managed_groups[0]["chat_id"], managed_groups[0]["chat_title"]
    elif len(managed_groups) > 1:
        return managed_groups[0]["chat_id"], managed_groups[0]["chat_title"]
    elif is_super:
        return None, "Barcha guruhlar jami"
    else:
        return -999999999, "Guruh topilmadi"

def get_report_keyboard(managed_groups: list = None, selected_chat_id: Optional[int] = None, is_super: bool = False) -> InlineKeyboardMarkup:
    buttons = []

    if managed_groups and len(managed_groups) > 1:
        group_btns = []
        for g in managed_groups[:3]:
            mark = "✅ " if selected_chat_id == g["chat_id"] else ""
            group_btns.append(InlineKeyboardButton(f"{mark}{g['chat_title']}", callback_data=f"selgrp_{g['chat_id']}"))
        if is_super:
            all_mark = "✅ " if selected_chat_id in (None, "all") else ""
            group_btns.append(InlineKeyboardButton(f"{all_mark}🌐 Barcha", callback_data="selgrp_all"))
        buttons.append(group_btns)

    buttons.extend([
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
    ])
    return InlineKeyboardMarkup(buttons)

async def _get_user_keyboard_params(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if msg and msg.chat and msg.chat.type in ("group", "supergroup"):
        return None, None, False

    db: Database = context.bot_data["db"]
    user_id = update.effective_user.id if update.effective_user else 0
    is_super = is_user_super_admin(user_id)
    managed_groups = await db.get_user_managed_groups(user_id, is_super_admin=is_super)
    selected_id = context.user_data.get("selected_chat_id")
    return managed_groups, selected_id, is_super

async def cmd_today_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)
    summary, text = await get_daily_report(db, chat_id=chat_id, chat_title=chat_title)

    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    await update.effective_message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))

async def cmd_yesterday_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)
    summary, text = await get_yesterday_report(db, chat_id=chat_id, chat_title=chat_title)

    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    await update.effective_message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))

async def cmd_weekly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)
    summary, text = await get_weekly_report(db, chat_id=chat_id, chat_title=chat_title)

    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    await update.effective_message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))

async def cmd_monthly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)
    summary, text = await get_monthly_report(db, chat_id=chat_id, chat_title=chat_title)

    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    await update.effective_message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))

async def cmd_yearly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)
    summary, text = await get_yearly_report(db, chat_id=chat_id, chat_title=chat_title)

    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    await update.effective_message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))

async def cmd_export_excel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)

    msg = update.effective_message
    wait_msg = await msg.reply_text("⏳ Excel fayl tayyorlanmoqda...")

    doc_title = f"{chat_title} Shartnomalar Hisoboti" if chat_title else "Shartnomalar Hisoboti"
    excel_stream = await create_excel_report(db, chat_id=chat_id, title=doc_title)
    file_bytes = excel_stream.getvalue()
    filename = f"shartnomalar_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"

    await msg.reply_document(
        document=file_bytes,
        filename=filename,
        caption=f"📊 <b>{doc_title} bo'yicha Excel hisoboti</b>",
        parse_mode="HTML"
    )
    try:
        await wait_msg.delete()
    except Exception:
        pass

# Callbacks
async def cb_select_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    if data == "selgrp_all":
        context.user_data["selected_chat_id"] = "all"
        await query.answer("Barcha guruhlar jami tanlandi.")
    elif data.startswith("selgrp_"):
        try:
            cid = int(data.replace("selgrp_", ""))
            context.user_data["selected_chat_id"] = cid
            await query.answer("Guruh tanlandi.")
        except Exception:
            await query.answer()

    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)
    summary, text = await get_monthly_report(db, chat_id=chat_id, chat_title=chat_title)

    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    except Exception:
        pass

async def cb_today_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)

    summary, text = await get_daily_report(db, chat_id=chat_id, chat_title=chat_title)
    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    except Exception:
        await query.message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    await query.answer()

async def cb_yesterday_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)

    summary, text = await get_yesterday_report(db, chat_id=chat_id, chat_title=chat_title)
    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    except Exception:
        await query.message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    await query.answer()

async def cb_weekly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)

    summary, text = await get_weekly_report(db, chat_id=chat_id, chat_title=chat_title)
    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    except Exception:
        await query.message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    await query.answer()

async def cb_monthly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)

    summary, text = await get_monthly_report(db, chat_id=chat_id, chat_title=chat_title)
    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    except Exception:
        await query.message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    await query.answer()

async def cb_yearly_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)

    summary, text = await get_yearly_report(db, chat_id=chat_id, chat_title=chat_title)
    mg, sel_id, is_sp = await _get_user_keyboard_params(update, context)
    try:
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    except Exception:
        await query.message.reply_html(text, reply_markup=get_report_keyboard(mg, sel_id, is_sp))
    await query.answer()

async def cb_excel_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    db: Database = context.bot_data["db"]
    chat_id, chat_title = await resolve_target_chat(update, context)
    await query.answer("Excel fayl tayyorlanmoqda...")

    doc_title = f"{chat_title} Shartnomalar Hisoboti" if chat_title else "Shartnomalar Hisoboti"
    excel_stream = await create_excel_report(db, chat_id=chat_id, title=doc_title)
    file_bytes = excel_stream.getvalue()
    filename = f"shartnomalar_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"

    await query.message.reply_document(
        document=file_bytes,
        filename=filename,
        caption=f"📊 <b>{doc_title} bo'yicha to'liq Excel hisoboti</b>",
        parse_mode="HTML"
    )

def get_reports_handlers():
    return [
        CommandHandler(["bugun", "hisobot"], cmd_today_report),
        CommandHandler("kecha", cmd_yesterday_report),
        CommandHandler("haftalik", cmd_weekly_report),
        CommandHandler("oylik", cmd_monthly_report),
        CommandHandler("yillik", cmd_yearly_report),
        CommandHandler("excel", cmd_export_excel),
        CallbackQueryHandler(cb_select_group, pattern="^selgrp_"),
        CallbackQueryHandler(cb_today_report, pattern="^rep_today$"),
        CallbackQueryHandler(cb_yesterday_report, pattern="^rep_yesterday$"),
        CallbackQueryHandler(cb_weekly_report, pattern="^rep_week$"),
        CallbackQueryHandler(cb_monthly_report, pattern="^rep_month$"),
        CallbackQueryHandler(cb_yearly_report, pattern="^rep_year$"),
        CallbackQueryHandler(cb_excel_report, pattern="^rep_excel$"),
    ]
