from typing import Optional
from database.models import ReportSummary

def format_currency(amount: int) -> str:
    """Formats 4600000 -> 4 600 000 so'm"""
    return f"{amount:,}".replace(",", " ") + " so'm"

def format_date_uz(date_str: str) -> str:
    """Converts YYYY-MM-DD -> DD.MM.YYYY"""
    try:
        parts = date_str.split("-")
        if len(parts) == 3:
            return f"{parts[2]}.{parts[1]}.{parts[0]}"
        return date_str
    except Exception:
        return date_str

def format_report_text(summary: ReportSummary, chat_title: Optional[str] = None) -> str:
    """Generates a structured, beautiful markdown report message for Telegram."""
    date_display = format_date_uz(summary.start_date)
    if summary.start_date != summary.end_date:
        date_display += f" — {format_date_uz(summary.end_date)}"

    title = summary.period_title or "SAVDO HISOBOTI"
    
    lines = [
        f"📊 <b>{title.upper()}</b> ({date_display})",
        "━━━━━━━━━━━━━━━━━━━━━━"
    ]
    
    if chat_title:
        lines.append(f"🏢 <b>Guruh:</b> {chat_title}")

    lines.append(f"📝 <b>Jami shartnomalar:</b> <code>{summary.total_contracts} ta</code>")
    lines.append(f"💰 <b>Umumiy savdo summasi:</b> <code>{format_currency(summary.total_amount)}</code>")
    
    if summary.total_contracts > 0:
        avg_amount = summary.total_amount // summary.total_contracts
        lines.append(f"💳 <b>O'rtacha bitta shartnoma:</b> <code>{format_currency(avg_amount)}</code>")
    
    # Device breakdown
    if summary.device_stats:
        lines.append("\n📱 <b>Sotilgan qurilmalar kesimida:</b>")
        for idx, dev in enumerate(summary.device_stats, 1):
            lines.append(f"  {idx}. <b>{dev.device_name}</b> — <code>{dev.count} ta</code> ({format_currency(dev.total_amount)})")
    else:
        lines.append("\n<i>Ushbu davrda sotilgan qurilmalar mavjud emas.</i>")

    # Seller breakdown
    if summary.seller_stats:
        lines.append("\n👨‍💼 <b>Xodimlar (sotuvchilar) kesimida:</b>")
        for idx, s in enumerate(summary.seller_stats, 1):
            uname_part = f" (@{s.sender_username})" if s.sender_username else ""
            lines.append(f"  {idx}. <b>{s.sender_name}</b>{uname_part} — <code>{s.count} ta</code> ({format_currency(s.total_amount)})")

    lines.append("━━━━━━━━━━━━━━━━━━━━━━")
    return "\n".join(lines)
