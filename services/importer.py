import json
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime

from database.db import Database, normalize_chat_id
from database.models import Contract
from services.parser import parse_contract_message

logger = logging.getLogger(__name__)

def extract_text_from_tg_message(msg: Dict[str, Any]) -> str:
    """Extracts raw text/caption from Telegram Desktop JSON message object."""
    text_data = msg.get("text", "")
    if isinstance(text_data, str):
        return text_data
    elif isinstance(text_data, list):
        parts = []
        for item in text_data:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "".join(parts)
    return ""

async def import_telegram_json(
    db: Database,
    file_path_or_content: str,
    override_chat_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Parses Telegram Desktop export (result.json) and imports all valid contracts into database.
    Returns summary statistics:
      - total_messages
      - imported_contracts
      - skipped_messages
      - earliest_date
      - latest_date
    """
    try:
        if file_path_or_content.strip().startswith("{"):
            data = json.loads(file_path_or_content)
        else:
            with open(file_path_or_content, 'r', encoding='utf-8') as f:
                data = json.load(f)
    except Exception as e:
        logger.error(f"Failed to read JSON: {e}")
        return {"error": f"JSON faylni o'qishda xatolik: {str(e)}"}

    messages = data.get("messages", [])
    chat_title = data.get("name", "Guruh")
    raw_chat_id = override_chat_id or data.get("id", 0)
    export_chat_id = normalize_chat_id(int(raw_chat_id)) if raw_chat_id else 0

    if not isinstance(messages, list):
        return {"error": "JSON faylda 'messages' ro'yxati topilmadi."}

    parsed_contracts: List[Contract] = []
    skipped = 0

    for msg in messages:
        if msg.get("type") != "message":
            skipped += 1
            continue

        raw_text = extract_text_from_tg_message(msg)
        if not raw_text or len(raw_text.strip()) < 5:
            skipped += 1
            continue

        # Extract message timestamp date as default fallback
        msg_date_str = msg.get("date", "")
        default_date = None
        if msg_date_str:
            try:
                default_date = msg_date_str.split("T")[0]
            except Exception:
                pass

        parsed = parse_contract_message(raw_text, default_date=default_date)
        if not parsed or parsed["amount"] <= 0:
            skipped += 1
            continue

        # Extract sender info
        from_id_raw = str(msg.get("from_id", "0"))
        sender_id = int(from_id_raw.replace("user", "").replace("channel", "")) if from_id_raw.replace("user", "").replace("channel", "").isdigit() else 0
        sender_name = msg.get("from") or "Noma'lum"

        contract = Contract(
            id=None,
            telegram_message_id=int(msg.get("id", 0)),
            chat_id=export_chat_id,
            chat_title=chat_title,
            sender_id=sender_id,
            sender_username=None,
            sender_name=sender_name,
            customer_name=parsed.get("customer_name"),
            customer_phone=parsed.get("customer_phone"),
            device_name=parsed.get("device_name", "Qurilma"),
            amount=parsed["amount"],
            contract_date=parsed["contract_date"],
            photo_id=msg.get("photo"),
            raw_text=raw_text,
            is_imported=1
        )
        parsed_contracts.append(contract)

    # Save to database in batch
    count = await db.batch_add_contracts(parsed_contracts)

    # Register group if not registered
    if export_chat_id:
        await db.register_group(export_chat_id, chat_title)

    dates = [c.contract_date for c in parsed_contracts if c.contract_date]
    earliest = min(dates) if dates else "—"
    latest = max(dates) if dates else "—"

    return {
        "success": True,
        "chat_title": chat_title,
        "total_messages": len(messages),
        "imported_contracts": count,
        "skipped_messages": skipped,
        "earliest_date": earliest,
        "latest_date": latest
    }
