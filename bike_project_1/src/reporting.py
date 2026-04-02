from __future__ import annotations

from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any, Dict, Iterable, List

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .config import REPORTS_DIR


HEADER_FILL = PatternFill(fill_type='solid', fgColor='1F4E78')


HEADER_FILL = PatternFill(fill_type='solid', fgColor='1F4E78')
PDF_FONT = 'AppFont'
PDF_FONT_BOLD = 'AppFont-Bold'


def _register_pdf_fonts() -> None:
    candidates = [
        (r'C:\Windows\Fonts\arial.ttf', r'C:\Windows\Fonts\arialbd.ttf'),
        (r'C:\Windows\Fonts\segoeui.ttf', r'C:\Windows\Fonts\segoeuib.ttf'),
        ('/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf', '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'),
        ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    ]

    if PDF_FONT in pdfmetrics.getRegisteredFontNames():
        return

    for regular_path, bold_path in candidates:
        if Path(regular_path).exists() and Path(bold_path).exists():
            pdfmetrics.registerFont(TTFont(PDF_FONT, regular_path))
            pdfmetrics.registerFont(TTFont(PDF_FONT_BOLD, bold_path))
            return

    raise FileNotFoundError(
        'Не найден подходящий TTF-шрифт для PDF-отчёта. '
        'Проверьте наличие Arial, Segoe UI, Noto Sans или DejaVu Sans.'
    )
_register_pdf_fonts()
    
SUBHEADER_FILL = PatternFill(fill_type='solid', fgColor='D9EAF7')
THIN_BORDER = Border(
    left=Side(style='thin', color='D9D9D9'),
    right=Side(style='thin', color='D9D9D9'),
    top=Side(style='thin', color='D9D9D9'),
    bottom=Side(style='thin', color='D9D9D9'),
)


def _normalize_records(history: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for item in history:
        records.append({
            'Дата и время': item.get('timestamp', ''),
            'Источник': item.get('source_type', ''),
            'Файл/источник': item.get('source_name', ''),
            'Велосипедов': int(item.get('bicycle_count', 0) or 0),
            'Средняя уверенность': float(item.get('avg_confidence', 0.0) or 0.0),
            'Время обработки, с': float(item.get('processing_time_sec', 0.0) or 0.0),
            'Комментарий': item.get('notes', ''),
        })
    return records


def summarize_history(history: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    records = list(history)
    counts = [int(x.get('bicycle_count', 0) or 0) for x in records]
    confidences = [float(x.get('avg_confidence', 0.0) or 0.0) for x in records if x.get('avg_confidence') is not None]
    times = [float(x.get('processing_time_sec', 0.0) or 0.0) for x in records]
    return {
        'records_total': len(records),
        'bikes_total': sum(counts),
        'bikes_max': max(counts) if counts else 0,
        'bikes_avg': round(mean(counts), 2) if counts else 0,
        'confidence_avg': round(mean(confidences), 3) if confidences else 0,
        'processing_time_avg': round(mean(times), 3) if times else 0,
        'generated_at': datetime.now().strftime('%d.%m.%Y %H:%M:%S'),
    }


def export_excel_report(history: Iterable[Dict[str, Any]], output_path: str | Path | None = None) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output = Path(output_path) if output_path else REPORTS_DIR / 'bike_detection_report.xlsx'
    normalized = _normalize_records(history)
    summary = summarize_history(history)

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        pd.DataFrame([
            ['Дата формирования', summary['generated_at']],
            ['Количество записей', summary['records_total']],
            ['Суммарно обнаружено велосипедов', summary['bikes_total']],
            ['Максимум на одном кадре', summary['bikes_max']],
            ['Среднее число велосипедов', summary['bikes_avg']],
            ['Средняя уверенность модели', summary['confidence_avg']],
            ['Среднее время обработки, с', summary['processing_time_avg']],
        ], columns=['Показатель', 'Значение']).to_excel(writer, index=False, sheet_name='Сводка')
        pd.DataFrame(normalized).to_excel(writer, index=False, sheet_name='История')

    wb = load_workbook(output)
    for ws in wb.worksheets:
        ws.freeze_panes = 'A2'
        for cell in ws[1]:
            cell.fill = HEADER_FILL
            cell.font = Font(color='FFFFFF', bold=True)
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = THIN_BORDER
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical='center', horizontal='left', wrap_text=True)
        widths = {}
        for row in ws.iter_rows():
            for cell in row:
                value = '' if cell.value is None else str(cell.value)
                widths[cell.column_letter] = max(widths.get(cell.column_letter, 0), min(len(value) + 2, 40))
        for col, width in widths.items():
            ws.column_dimensions[col].width = max(14, width)
        if ws.title == 'История':
            for col in ['D', 'E', 'F']:
                for cell in ws[col][1:]:
                    if col == 'D':
                        cell.number_format = '0'
                    else:
                        cell.number_format = '0.000'
        ws.sheet_view.showGridLines = False
    wb.save(output)
    return output


def export_pdf_report(history: Iterable[Dict[str, Any]], output_path: str | Path | None = None) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output = Path(output_path) if output_path else REPORTS_DIR / 'bike_detection_report.pdf'
    records = _normalize_records(history)
    summary = summarize_history(history)

    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'TitleCustom',
        parent=styles['Title'],
        fontName=PDF_FONT_BOLD,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#17365D'),
        spaceAfter=10,
    )
    body_style = ParagraphStyle(
        'BodyCustom',
        parent=styles['BodyText'],
        fontName=PDF_FONT,
        fontSize=10,
        leading=14,
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        'SubtitleCustom',
        parent=styles['Heading2'],
        fontName=PDF_FONT_BOLD,
        fontSize=12,
        leading=14,
        textColor=colors.HexColor('#1F4E78'),
        spaceBefore=8,
        spaceAfter=6,
    )

    story = [
        Paragraph('Отчёт по учёту велосипедов на парковке у метро', title_style),
        Paragraph(
            'Документ сформирован автоматически на основе сохранённой истории запросов веб-приложения компьютерного зрения.',
            body_style,
        ),
        Spacer(1, 4),
        Paragraph('Сводная статистика', subtitle_style),
    ]

    summary_table = Table(
        [
            ['Показатель', 'Значение'],
            ['Дата формирования', summary['generated_at']],
            ['Количество записей', summary['records_total']],
            ['Суммарно обнаружено велосипедов', summary['bikes_total']],
            ['Максимум на одном кадре', summary['bikes_max']],
            ['Среднее число велосипедов', summary['bikes_avg']],
            ['Средняя уверенность модели', summary['confidence_avg']],
            ['Среднее время обработки, с', summary['processing_time_avg']],
        ],
        colWidths=[85 * mm, 75 * mm],
    )
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1F4E78')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, -1), PDF_FONT),
        ('FONTNAME', (0, 0), (-1, 0), PDF_FONT_BOLD),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#D9D9D9')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#F7FBFF')),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story += [summary_table, Spacer(1, 8), Paragraph('Детализация истории', subtitle_style)]

    history_rows = [['Дата и время', 'Источник', 'Файл', 'Велосипеды', 'Уверенность', 'Время, с']]
    for row in records[:25]:
        history_rows.append([
            row['Дата и время'], row['Источник'], row['Файл/источник'], row['Велосипедов'],
            f"{row['Средняя уверенность']:.3f}", f"{row['Время обработки, с']:.3f}"
        ])
    if len(history_rows) == 1:
        history_rows.append(['—', '—', 'История пуста', 0, '0.000', '0.000'])

    history_table = Table(history_rows, colWidths=[32 * mm, 22 * mm, 52 * mm, 18 * mm, 22 * mm, 20 * mm])
    history_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#D9EAF7')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#17365D')),
        ('FONTNAME', (0, 0), (-1, -1), PDF_FONT),
        ('FONTNAME', (0, 0), (-1, 0), PDF_FONT_BOLD),
        ('GRID', (0, 0), (-1, -1), 0.35, colors.HexColor('#D0D7DE')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (3, 1), (-1, -1), 'CENTER'),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(history_table)
    doc.build(story)
    return output
