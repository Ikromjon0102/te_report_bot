import aiosqlite
import logging
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, date
from .models import Contract, DeviceStat, SellerStat, ReportSummary

logger = logging.getLogger(__name__)

def normalize_chat_id(chat_id: int) -> int:
    """Normalizes Telegram chat ID so positive IDs from JSON export become negative."""
    if chat_id > 0:
        return -abs(chat_id)
    return chat_id

class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path

    async def init_db(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                CREATE TABLE IF NOT EXISTS contracts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_message_id INTEGER NOT NULL,
                    chat_id INTEGER NOT NULL,
                    chat_title TEXT,
                    sender_id INTEGER NOT NULL,
                    sender_username TEXT,
                    sender_name TEXT,
                    customer_name TEXT,
                    customer_phone TEXT,
                    device_name TEXT NOT NULL,
                    amount INTEGER NOT NULL,
                    contract_date TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    photo_id TEXT,
                    raw_text TEXT,
                    is_imported INTEGER DEFAULT 0,
                    UNIQUE(chat_id, telegram_message_id)
                )
            ''')

            await db.execute('''
                CREATE TABLE IF NOT EXISTS registered_groups (
                    chat_id INTEGER PRIMARY KEY,
                    chat_title TEXT,
                    is_active INTEGER DEFAULT 1,
                    report_time TEXT DEFAULT '22:00',
                    notify_on_save INTEGER DEFAULT 0,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            await db.execute('''
                CREATE TABLE IF NOT EXISTS group_admins (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    user_name TEXT,
                    user_username TEXT,
                    PRIMARY KEY (chat_id, user_id)
                )
            ''')

            await db.execute('''
                CREATE TABLE IF NOT EXISTS bot_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            ''')

            await db.execute('CREATE INDEX IF NOT EXISTS idx_contracts_date ON contracts (contract_date)')
            await db.execute('CREATE INDEX IF NOT EXISTS idx_contracts_chat ON contracts (chat_id)')
            await db.execute('CREATE INDEX IF NOT EXISTS idx_contracts_chat_msg ON contracts (chat_id, telegram_message_id)')

            # Cleanup / Merge duplicate positive chat_ids into negative chat_ids
            cursor = await db.execute("SELECT DISTINCT chat_id FROM registered_groups WHERE chat_id > 0")
            pos_groups = await cursor.fetchall()
            for row in pos_groups:
                pos_id = row[0]
                neg_id = -abs(pos_id)
                logger.info(f"Merging positive chat_id {pos_id} into normalized {neg_id}")
                await db.execute("UPDATE OR IGNORE contracts SET chat_id = ? WHERE chat_id = ?", (neg_id, pos_id))
                await db.execute("DELETE FROM contracts WHERE chat_id = ?", (pos_id,))
                await db.execute("INSERT OR IGNORE INTO registered_groups (chat_id, chat_title) SELECT ?, chat_title FROM registered_groups WHERE chat_id = ?", (neg_id, pos_id))
                await db.execute("DELETE FROM registered_groups WHERE chat_id = ?", (pos_id,))

            await db.commit()
            logger.info('Database initialized and chat IDs normalized successfully.')

    async def add_or_update_contract(self, contract: Contract) -> Tuple[bool, int]:
        c_chat_id = normalize_chat_id(contract.chat_id)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT id FROM contracts WHERE chat_id = ? AND telegram_message_id = ?',
                (c_chat_id, contract.telegram_message_id)
            )
            row = await cursor.fetchone()

            if row:
                contract_id = row[0]
                await db.execute('''
                    UPDATE contracts 
                    SET chat_title = ?, sender_username = ?, sender_name = ?,
                        customer_name = ?, customer_phone = ?, device_name = ?,
                        amount = ?, contract_date = ?, photo_id = ?, raw_text = ?
                    WHERE id = ?
                ''', (
                    contract.chat_title, contract.sender_username, contract.sender_name,
                    contract.customer_name, contract.customer_phone, contract.device_name,
                    contract.amount, contract.contract_date, contract.photo_id, contract.raw_text,
                    contract_id
                ))
                await db.commit()
                return False, contract_id
            else:
                cursor = await db.execute('''
                    INSERT INTO contracts (
                        telegram_message_id, chat_id, chat_title, sender_id,
                        sender_username, sender_name, customer_name, customer_phone,
                        device_name, amount, contract_date, photo_id, raw_text, is_imported
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    contract.telegram_message_id, c_chat_id, contract.chat_title,
                    contract.sender_id, contract.sender_username, contract.sender_name,
                    contract.customer_name, contract.customer_phone, contract.device_name,
                    contract.amount, contract.contract_date, contract.photo_id,
                    contract.raw_text, contract.is_imported
                ))
                contract_id = cursor.lastrowid
                await db.commit()
                return True, contract_id

    async def batch_add_contracts(self, contracts: List[Contract]) -> int:
        if not contracts:
            return 0
        async with aiosqlite.connect(self.db_path) as db:
            count = 0
            for c in contracts:
                c_chat_id = normalize_chat_id(c.chat_id)
                await db.execute('''
                    INSERT INTO contracts (
                        telegram_message_id, chat_id, chat_title, sender_id,
                        sender_username, sender_name, customer_name, customer_phone,
                        device_name, amount, contract_date, photo_id, raw_text, is_imported
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(chat_id, telegram_message_id) DO UPDATE SET
                        chat_title=excluded.chat_title,
                        sender_username=excluded.sender_username,
                        sender_name=excluded.sender_name,
                        customer_name=excluded.customer_name,
                        customer_phone=excluded.customer_phone,
                        device_name=excluded.device_name,
                        amount=excluded.amount,
                        contract_date=excluded.contract_date,
                        raw_text=excluded.raw_text,
                        is_imported=excluded.is_imported
                ''', (
                    c.telegram_message_id, c_chat_id, c.chat_title,
                    c.sender_id, c.sender_username, c.sender_name,
                    c.customer_name, c.customer_phone, c.device_name,
                    c.amount, c.contract_date, c.photo_id, c.raw_text, c.is_imported
                ))
                count += 1
            await db.commit()
            return count

    async def delete_contract_by_message(self, chat_id: int, message_id: int) -> bool:
        c_chat_id = normalize_chat_id(chat_id)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'DELETE FROM contracts WHERE chat_id = ? AND telegram_message_id = ?',
                (c_chat_id, message_id)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def register_group(self, chat_id: int, chat_title: str, report_time: str = '22:00'):
        c_chat_id = normalize_chat_id(chat_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                INSERT INTO registered_groups (chat_id, chat_title, report_time, is_active)
                VALUES (?, ?, ?, 1)
                ON CONFLICT(chat_id) DO UPDATE SET
                    chat_title = excluded.chat_title,
                    is_active = 1
            ''', (c_chat_id, chat_title, report_time))
            await db.commit()

    async def register_group_admin(self, chat_id: int, user_id: int, user_name: str = '', user_username: Optional[str] = None):
        c_chat_id = normalize_chat_id(chat_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                INSERT INTO group_admins (chat_id, user_id, user_name, user_username)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(chat_id, user_id) DO UPDATE SET
                    user_name = excluded.user_name,
                    user_username = excluded.user_username
            ''', (c_chat_id, user_id, user_name, user_username))
            await db.commit()

    async def get_user_managed_groups(self, user_id: int, is_super_admin: bool = False) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if is_super_admin:
                cursor = await db.execute('SELECT * FROM registered_groups WHERE is_active = 1 ORDER BY joined_at DESC')
            else:
                cursor = await db.execute('''
                    SELECT g.* FROM registered_groups g
                    INNER JOIN group_admins ga ON g.chat_id = ga.chat_id
                    WHERE ga.user_id = ? AND g.is_active = 1
                    ORDER BY g.joined_at DESC
                ''', (user_id,))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_groups_by_report_time(self, report_time: str) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM registered_groups WHERE is_active = 1 AND report_time = ?',
                (report_time,)
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_group(self, chat_id: int) -> Optional[Dict[str, Any]]:
        c_chat_id = normalize_chat_id(chat_id)
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM registered_groups WHERE chat_id = ?', (c_chat_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_active_groups(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM registered_groups WHERE is_active = 1')
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_all_registered_groups(self) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM registered_groups ORDER BY joined_at DESC')
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def update_group_settings(self, chat_id: int, report_time: Optional[str] = None, is_active: Optional[int] = None):
        c_chat_id = normalize_chat_id(chat_id)
        async with aiosqlite.connect(self.db_path) as db:
            updates = []
            params = []
            if report_time is not None:
                updates.append('report_time = ?')
                params.append(report_time)
            if is_active is not None:
                updates.append('is_active = ?')
                params.append(is_active)
            if updates:
                params.append(c_chat_id)
                await db.execute(f'UPDATE registered_groups SET {", ".join(updates)} WHERE chat_id = ?', params)
                await db.commit()

    async def get_stats_by_period(
        self,
        start_date: str,
        end_date: str,
        chat_id: Optional[int] = None,
        period_title: str = ''
    ) -> ReportSummary:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            
            filter_sql = 'WHERE contract_date BETWEEN ? AND ?'
            params: List[Any] = [start_date, end_date]
            if chat_id is not None:
                c_chat_id = normalize_chat_id(chat_id)
                filter_sql += ' AND chat_id = ?'
                params.append(c_chat_id)

            cursor = await db.execute(
                f'SELECT COUNT(*) as total_count, COALESCE(SUM(amount), 0) as total_sum FROM contracts {filter_sql}',
                params
            )
            totals = await cursor.fetchone()
            total_contracts = totals['total_count'] if totals else 0
            total_amount = totals['total_sum'] if totals else 0

            cursor = await db.execute(
                f'''
                SELECT device_name, COUNT(*) as count, SUM(amount) as total_amount
                FROM contracts
                {filter_sql}
                GROUP BY LOWER(TRIM(device_name))
                ORDER BY count DESC, total_amount DESC
                ''',
                params
            )
            device_rows = await cursor.fetchall()
            device_stats = [
                DeviceStat(
                    device_name=r['device_name'],
                    count=r['count'],
                    total_amount=r['total_amount']
                ) for r in device_rows
            ]

            cursor = await db.execute(
                f'''
                SELECT sender_id, sender_name, sender_username, COUNT(*) as count, SUM(amount) as total_amount
                FROM contracts
                {filter_sql}
                GROUP BY sender_id
                ORDER BY count DESC, total_amount DESC
                ''',
                params
            )
            seller_rows = await cursor.fetchall()
            seller_stats = [
                SellerStat(
                    sender_id=r['sender_id'],
                    sender_name=r['sender_name'] or 'Noma\'lum xodim',
                    sender_username=r['sender_username'],
                    count=r['count'],
                    total_amount=r['total_amount']
                ) for r in seller_rows
            ]

            return ReportSummary(
                period_title=period_title,
                start_date=start_date,
                end_date=end_date,
                total_contracts=total_contracts,
                total_amount=total_amount,
                device_stats=device_stats,
                seller_stats=seller_stats
            )

    async def get_all_contracts(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        chat_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            query = 'SELECT * FROM contracts WHERE 1=1'
            params: List[Any] = []
            if start_date:
                query += ' AND contract_date >= ?'
                params.append(start_date)
            if end_date:
                query += ' AND contract_date <= ?'
                params.append(end_date)
            if chat_id is not None:
                c_chat_id = normalize_chat_id(chat_id)
                query += ' AND chat_id = ?'
                params.append(c_chat_id)
            
            query += ' ORDER BY contract_date DESC, id DESC'
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_db_overall_summary(self) -> Dict[str, Any]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('''
                SELECT 
                    COUNT(*) as total_contracts,
                    COALESCE(SUM(amount), 0) as total_amount,
                    MIN(contract_date) as first_date,
                    MAX(contract_date) as last_date,
                    (SELECT COUNT(*) FROM registered_groups WHERE is_active = 1) as total_groups,
                    COUNT(DISTINCT sender_id) as total_sellers
                FROM contracts
            ''')
            row = await cursor.fetchone()
            return dict(row) if row else {}

    async def get_setting(self, key: str, default: Optional[str] = None) -> Optional[str]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT value FROM bot_settings WHERE key = ?', (key,))
            row = await cursor.fetchone()
            return row[0] if row else default

    async def set_setting(self, key: str, value: str):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                INSERT INTO bot_settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
            ''', (key, value))
            await db.commit()
