from dataclasses import dataclass
from typing import Optional, List
from datetime import datetime

@dataclass
class Contract:
    id: Optional[int]
    telegram_message_id: int
    chat_id: int
    chat_title: Optional[str]
    sender_id: int
    sender_username: Optional[str]
    sender_name: Optional[str]
    customer_name: Optional[str]
    customer_phone: Optional[str]
    device_name: str
    amount: int
    contract_date: str  # YYYY-MM-DD
    created_at: Optional[str] = None
    photo_id: Optional[str] = None
    raw_text: Optional[str] = None
    is_imported: int = 0

@dataclass
class DeviceStat:
    device_name: str
    count: int
    total_amount: int

@dataclass
class SellerStat:
    sender_id: int
    sender_name: str
    sender_username: Optional[str]
    count: int
    total_amount: int

@dataclass
class ReportSummary:
    period_title: str
    start_date: str
    end_date: str
    total_contracts: int
    total_amount: int
    device_stats: List[DeviceStat]
    seller_stats: List[SellerStat]
