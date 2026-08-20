import re
from typing import Optional, Dict, Any, Tuple
from datetime import datetime
import pytz

UZB_PHONE_PATTERN = re.compile(
    r'(?:\+?998[\s\-]?)?(?:9[01345789]|88|33|77|70|71|78)[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}'
)

DATE_PATTERN = re.compile(
    r'(\b\d{1,2}[\.\/\-]\d{1,2}[\.\/\-]\d{2,4}\b|\b\d{4}[\.\/\-]\d{1,2}[\.\/\-]\d{1,2}\b)'
)

# Common device brand / gadget keywords to identify device line
DEVICE_KEYWORDS = [
    'iphone', 'samsung', 'redmi', 'xiaomi', 'poco', 'honor', 'vivo', 'oppo', 
    'realme', 'huawei', 'artel', 'infinix', 'tecno', 'apple', 'macbook', 'ipad', 
    'watch', 'airpods', 'galaxy', 'pro', 'max', 'plus', 'ultra', 'mini', 
    'noutbuk', 'laptop', 'planshet', 'smart', 'playstation', 'ps4', 'ps5'
]

def clean_phone_number(raw_phone: str) -> str:
    """Normalizes phone number into +998XXXXXXXXX format."""
    digits = re.sub(r'\D', '', raw_phone)
    if digits.startswith('998') and len(digits) == 12:
        return f"+{digits}"
    elif len(digits) == 9:
        return f"+998{digits}"
    elif len(digits) > 9:
        if digits.startswith('998'):
            return f"+{digits[:12]}"
        return f"+998{digits[-9:]}"
    return raw_phone.strip()

def parse_date_string(raw_date: str) -> Optional[str]:
    """Parses date string into standard ISO YYYY-MM-DD format."""
    if not raw_date:
        return None
    raw_date = raw_date.strip().replace('/', '.').replace('-', '.')
    parts = raw_date.split('.')
    try:
        if len(parts) == 3:
            # Check if YYYY.MM.DD or DD.MM.YYYY
            if len(parts[0]) == 4:
                year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
            else:
                day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
                if year < 100:
                    year += 2000
            
            dt = datetime(year, month, day)
            return dt.strftime('%Y-%m-%d')
    except Exception:
        pass
    return None

def parse_amount(text_line: str) -> Optional[int]:
    """
    Extracts price amount from line. E.g. '4.600.000', '3 400 000 so\'m', '1000000', '$400'.
    Returns integer value in UZS or None.
    """
    # Remove currency words
    clean = re.sub(r"(?i)(so'?m|sum|uzs|y\.e|ye|usd|\$)", '', text_line).strip()
    
    # Check if it contains digits with separators like 4.600.000 or 4,600,000 or 4 600 000
    digits_only = re.sub(r'[\s\.,_]', '', clean)
    if digits_only.isdigit():
        num = int(digits_only)
        # Avoid treating phone numbers as amount (phones are 998... or 9 digits like 941747431)
        if len(digits_only) == 9 and (digits_only.startswith(('90', '91', '93', '94', '95', '97', '98', '99', '88', '33', '77', '70'))):
            return None
        if len(digits_only) == 12 and digits_only.startswith('998'):
            return None
        # Price should be reasonable (e.g. >= 10,000 UZS)
        if num >= 10000:
            return num
        elif num > 0 and '$' in text_line:  # USD amount e.g. $300 -> convert to ~UZS or store as is
            return num * 12800  # approx rate if USD
    return None

def parse_contract_message(text: str, default_date: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Parses a contract message or photo caption from the store group.
    
    Returns a dict with:
        customer_name: Optional[str]
        customer_phone: Optional[str]
        device_name: str
        amount: int
        contract_date: str (YYYY-MM-DD)
        raw_text: str
    or None if the message does not match a sale/contract format.
    """
    if not text or len(text.strip()) < 5:
        return None

    lines = [line.strip() for line in text.strip().split('\n') if line.strip()]
    if not lines:
        return None

    customer_phone: Optional[str] = None
    contract_date: Optional[str] = None
    amount: Optional[int] = None
    device_name: Optional[str] = None
    customer_name: Optional[str] = None

    used_line_indices = set()

    # Step 1: Find Phone number
    for idx, line in enumerate(lines):
        phone_match = UZB_PHONE_PATTERN.search(line)
        if phone_match and not customer_phone:
            customer_phone = clean_phone_number(phone_match.group(0))
            used_line_indices.add(idx)
            break

    # Step 2: Find Date
    for idx, line in enumerate(lines):
        if idx in used_line_indices:
            continue
        date_match = DATE_PATTERN.search(line)
        if date_match and not contract_date:
            parsed_d = parse_date_string(date_match.group(0))
            if parsed_d:
                contract_date = parsed_d
                used_line_indices.add(idx)
                break

    # Step 3: Find Amount
    for idx, line in enumerate(lines):
        if idx in used_line_indices:
            continue
        parsed_amt = parse_amount(line)
        if parsed_amt is not None and amount is None:
            amount = parsed_amt
            used_line_indices.add(idx)
            break

    # If amount is still not found, we can't consider it a complete contract post
    if amount is None:
        return None

    # Step 4: Determine Customer Name and Device Name from remaining lines
    remaining_lines = [(idx, line) for idx, line in enumerate(lines) if idx not in used_line_indices]

    if len(remaining_lines) == 1:
        # Only 1 line left -> device name
        device_name = remaining_lines[0][1]
    elif len(remaining_lines) >= 2:
        # Multiple lines left. Check if one line contains device keywords
        device_candidate_idx = None
        for i, (orig_idx, line) in enumerate(remaining_lines):
            lower_line = line.lower()
            if any(k in lower_line for k in DEVICE_KEYWORDS):
                device_candidate_idx = i
                break

        if device_candidate_idx is not None:
            device_name = remaining_lines[device_candidate_idx][1]
            name_lines = [line for i, (orig_idx, line) in enumerate(remaining_lines) if i != device_candidate_idx]
            if name_lines:
                customer_name = " ".join(name_lines)
        else:
            # If no keyword matched, assume line 0 is customer name, line 1 is device name (or vice versa based on position)
            # Usually Customer Name is at top (before phone), Device is after phone
            customer_name = remaining_lines[0][1]
            device_name = remaining_lines[1][1]

    # Fallback for device name if not extracted
    if not device_name:
        # If there are any lines before amount, use them
        if lines:
            device_name = lines[0]
        else:
            device_name = "Qurilma"

    # Clean up device name (remove excessive symbols)
    device_name = re.sub(r'^[-\*\•\d\.\)\s]+', '', device_name).strip()

    # Clean up customer name if it looks like a date or number
    if customer_name:
        customer_name = re.sub(r'^[-\*\•\s]+', '', customer_name).strip()
        if not re.search(r'[a-zA-Zа-яА-ЯўқғҳЎҚҒҲ]', customer_name):
            customer_name = None

    # Default date if not provided in message
    if not contract_date:
        if default_date:
            contract_date = default_date
        else:
            tashkent_tz = pytz.timezone('Asia/Tashkent')
            contract_date = datetime.now(tashkent_tz).strftime('%Y-%m-%d')

    return {
        'customer_name': customer_name,
        'customer_phone': customer_phone,
        'device_name': device_name,
        'amount': amount,
        'contract_date': contract_date,
        'raw_text': text
    }
