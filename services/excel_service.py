import io
from typing import Optional, List, Dict, Any
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from database.db import Database
from utils.formatters import format_date_uz

def generate_contracts_excel(contracts: List[Dict[str, Any]], title: str = "Shartnomalar Hisoboti") -> io.BytesIO:
    wb = openpyxl.Workbook()
    
    # Sheet 1: Barcha shartnomalar
    ws = wb.active
    ws.title = "Shartnomalar"
    ws.views.sheetView[0].showGridLines = True

    # Colors and Styles
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    
    title_font = Font(name="Calibri", size=15, bold=True, color="1F4E78")
    subtitle_font = Font(name="Calibri", size=10, italic=True, color="595959")
    
    total_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    total_font = Font(name="Calibri", size=11, bold=True, color="000000")
    
    zebra_fill = PatternFill(start_color="F9FBFD", end_color="F9FBFD", fill_type="solid")
    
    thin_border = Border(
        left=Side(style='thin', color='D3D3D3'),
        right=Side(style='thin', color='D3D3D3'),
        top=Side(style='thin', color='D3D3D3'),
        bottom=Side(style='thin', color='D3D3D3')
    )
    
    total_top_border = Border(
        top=Side(style='thin', color='000000'),
        bottom=Side(style='double', color='000000')
    )

    # 1. Document Title
    ws.merge_cells("A1:I1")
    ws["A1"] = f"📊 {title.upper()}"
    ws["A1"].font = title_font
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:I2")
    ws["A2"] = f"Eksport qilingan vaqt: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    ws["A2"].font = subtitle_font
    ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 18

    # 2. Table Headers
    headers = [
        "№", "Sana", "Xodim / Sotuvchi", "Mijoz F.I.O",
        "Telefon", "Qurilma / Mahsulot", "Summa (so'm)", "Guruh", "Kiritilgan vaqt"
    ]
    
    ws.row_dimensions[4].height = 25
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=4, column=col_num, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border

    # 3. Data Rows
    current_row = 5
    for idx, c in enumerate(contracts, 1):
        ws.row_dimensions[current_row].height = 20
        
        c_date = format_date_uz(c.get('contract_date', ''))
        seller = c.get('sender_name') or 'Noma\'lum'
        if c.get('sender_username'):
            seller += f" (@{c.get('sender_username')})"
        customer = c.get('customer_name') or '—'
        phone = c.get('customer_phone') or '—'
        device = c.get('device_name', '')
        amount = int(c.get('amount', 0))
        group = c.get('chat_title') or 'Asosiy'
        created_at = c.get('created_at', '')

        row_values = [
            idx, c_date, seller, customer, phone, device, amount, group, created_at
        ]

        is_even = (idx % 2 == 0)

        for col_num, val in enumerate(row_values, 1):
            cell = ws.cell(row=current_row, column=col_num, value=val)
            cell.border = thin_border
            if is_even:
                cell.fill = zebra_fill
            
            # Alignments
            if col_num == 1:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_num in (2, 5, 9):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_num == 7:
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = '#,##0 "so\'m"'
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

        current_row += 1

    # 4. Totals Row
    if contracts:
        ws.row_dimensions[current_row].height = 24
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=6)
        total_label_cell = ws.cell(row=current_row, column=1, value="JAMI:")
        total_label_cell.font = total_font
        total_label_cell.fill = total_fill
        total_label_cell.alignment = Alignment(horizontal="right", vertical="center")

        for col in range(1, 7):
            ws.cell(row=current_row, column=col).fill = total_fill
            ws.cell(row=current_row, column=col).border = total_top_border

        sum_cell = ws.cell(row=current_row, column=7, value=f"=SUM(G5:G{current_row - 1})")
        sum_cell.font = total_font
        sum_cell.fill = total_fill
        sum_cell.alignment = Alignment(horizontal="right", vertical="center")
        sum_cell.number_format = '#,##0 "so\'m"'
        sum_cell.border = total_top_border

        for col in range(8, 10):
            empty_cell = ws.cell(row=current_row, column=col, value="")
            empty_cell.fill = total_fill
            empty_cell.border = total_top_border

    # 5. Auto-fit Column Widths
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_str = str(cell.value or '')
            if cell.number_format and 'so\'m' in cell.number_format and isinstance(cell.value, (int, float)):
                val_str = f"{int(cell.value):,} so'm"
            max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    ws.column_dimensions["A"].width = 6   # №
    ws.column_dimensions["B"].width = 14  # Sana
    ws.column_dimensions["E"].width = 17  # Telefon
    ws.column_dimensions["G"].width = 20  # Summa

    # Save to BytesIO
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output

async def create_excel_report(
    db: Database,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    chat_id: Optional[int] = None,
    title: str = "Shartnomalar Hisoboti"
) -> io.BytesIO:
    contracts = await db.get_all_contracts(start_date=start_date, end_date=end_date, chat_id=chat_id)
    return generate_contracts_excel(contracts, title=title)
