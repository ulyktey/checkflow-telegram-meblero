"""Formatted Excel export of parsed UAH receipts for selected projects."""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo
from sqlalchemy import text

from shared.audit import engine


def export_projects_xlsx(project_ids: list[int], date_from: date | None = None, date_to: date | None = None) -> bytes:
    if date_from and date_to and date_from > date_to:
        raise ValueError("invalid_date_range")
    selected = sorted(set(project_ids))
    if not selected:
        raise ValueError("project_selection_required")

    with engine.connect() as connection:
        projects = connection.execute(
            text("""SELECT id, name, created_at FROM projects WHERE id = ANY(:ids)
                   ORDER BY name"""), {"ids": selected},
        ).mappings().all()
        if len(projects) != len(selected):
            raise ValueError("project_not_found")
        receipts = connection.execute(
            text("""SELECT * FROM (
                     SELECT COALESCE(review.project_id, media.project_id) AS project_id,
                            project.name AS project_name, 'Зображення'::TEXT AS source_type,
                            media.id AS receipt_id, message.message_id,
                            COALESCE(review.receipt_date, extraction.receipt_date,
                                     (message.sent_at AT TIME ZONE 'UTC')::date) AS receipt_date,
                            COALESCE(review.payable_total, extraction.payable_total) AS amount,
                            upper(btrim(COALESCE(review.currency, extraction.currency))) AS currency,
                            COALESCE(review.document_type, extraction.document_type, 'unknown') AS document_type,
                            COALESCE(review.payment_mark, extraction.payment_mark, 'unknown') AS payment_mark,
                            message.text AS source_text, message.sent_at
                     FROM media_files media
                     JOIN telegram_messages message ON message.id = media.telegram_message_id
                     LEFT JOIN receipt_reviews review ON review.media_file_id = media.id
                     JOIN projects project ON project.id = COALESCE(review.project_id, media.project_id)
                     LEFT JOIN LATERAL (
                         SELECT candidate.* FROM receipt_extractions candidate
                         WHERE candidate.media_file_id = media.id
                         ORDER BY candidate.created_at DESC LIMIT 1
                     ) extraction ON true
                     WHERE COALESCE(review.project_id, media.project_id) = ANY(:ids)
                       AND COALESCE(review.payable_total, extraction.payable_total) IS NOT NULL
                       AND upper(btrim(COALESCE(review.currency, extraction.currency))) = 'UAH'
                       AND COALESCE(review.status, 'pending') NOT IN ('rejected', 'duplicate')
                       AND media.exact_duplicate_of_media_id IS NULL
                       AND NOT EXISTS (SELECT 1 FROM receipt_duplicate_matches matches
                                       WHERE matches.status = 'possible'
                                         AND media.id IN (matches.candidate_media_id, matches.matched_media_id))
                     UNION ALL
                     SELECT receipt.project_id, project.name, 'Текстове повідомлення'::TEXT,
                            receipt.id, message.message_id,
                            COALESCE(receipt.receipt_date, (message.sent_at AT TIME ZONE 'UTC')::date),
                            receipt.payable_total, upper(btrim(receipt.currency)), 'text_message',
                            receipt.payment_mark, message.text, message.sent_at
                     FROM text_receipts receipt
                     JOIN projects project ON project.id = receipt.project_id
                     JOIN telegram_messages message ON message.id = receipt.telegram_message_row_id
                     WHERE receipt.project_id = ANY(:ids) AND receipt.status = 'confirmed'
                 ) parsed
                 WHERE (CAST(:date_from AS DATE) IS NULL OR receipt_date >= CAST(:date_from AS DATE))
                   AND (CAST(:date_to AS DATE) IS NULL OR receipt_date <= CAST(:date_to AS DATE))
                 ORDER BY project_name, receipt_date, sent_at, receipt_id"""),
            {"ids": selected, "date_from": date_from, "date_to": date_to},
        ).mappings().all()

    by_project: dict[int, list[Any]] = {int(project["id"]): [] for project in projects}
    for receipt in receipts:
        by_project[int(receipt["project_id"])].append(receipt)

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Підсумок"
    detail = workbook.create_sheet("Чеки")
    navy = "1F3D68"
    pale_blue = "EAF1FA"
    white_font = Font(color="FFFFFF", bold=True)
    title_font = Font(name="Aptos Display", size=18, bold=True, color=navy)
    subtitle_font = Font(name="Aptos", size=10, color="66758B")
    thin_blue = Side(style="thin", color="D9E2EF")
    money_format = '#,##0.00 "грн"'

    summary.merge_cells("A1:D1")
    summary["A1"] = "Витрати за проєктами"
    summary["A1"].font = title_font
    summary.merge_cells("A2:D2")
    period = f"{date_from.strftime('%d.%m.%Y') if date_from else 'без початкової дати'} — {date_to.strftime('%d.%m.%Y') if date_to else 'без кінцевої дати'}" if date_from or date_to else "весь час"
    summary["A2"] = f"Період: {period} · Експортовано: {datetime.now().astimezone().strftime('%d.%m.%Y %H:%M')} · Валюта: гривня"
    summary["A2"].font = subtitle_font
    headers = ["Проєкт", "Створено", "Кількість чеків", "Загальна сума, грн"]
    for column, value in enumerate(headers, 1):
        cell = summary.cell(4, column, value)
        cell.fill = PatternFill("solid", fgColor=navy)
        cell.font = white_font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    summary.row_dimensions[4].height = 30

    grand_total = 0
    for index, project in enumerate(projects, 5):
        rows = by_project[int(project["id"])]
        total = sum((row["amount"] for row in rows), start=0)
        grand_total += total
        values = [project["name"], project["created_at"].date().isoformat(), len(rows), float(total)]
        for column, value in enumerate(values, 1):
            cell = summary.cell(index, column, _safe_text(value) if isinstance(value, str) else value)
            cell.border = Border(bottom=thin_blue)
            cell.fill = PatternFill("solid", fgColor="FFFFFF" if index % 2 else pale_blue)
        summary.cell(index, 4).number_format = money_format

    total_row = len(projects) + 5
    summary.cell(total_row, 1, "ЗАГАЛОМ")
    summary.cell(total_row, 3, sum(len(rows) for rows in by_project.values()))
    summary.cell(total_row, 4, float(grand_total)).number_format = money_format
    for cell in summary[total_row]:
        cell.font = Font(bold=True, color=navy)
        cell.border = Border(top=Side(style="medium", color=navy))
    for column, width in {"A": 34, "B": 18, "C": 19, "D": 25}.items():
        summary.column_dimensions[column].width = width
    summary.freeze_panes = "A5"
    summary.auto_filter.ref = f"A4:D{len(projects) + 4}"

    detail_headers = ["Проєкт", "№ чека", "Дата", "Сума, грн", "Джерело", "Тип документа", "Оплата", "Повідомлення Telegram"]
    for column, value in enumerate(detail_headers, 1):
        cell = detail.cell(1, column, value)
        cell.fill = PatternFill("solid", fgColor=navy)
        cell.font = white_font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    detail.row_dimensions[1].height = 30
    for index, receipt in enumerate(receipts, 2):
        values = [receipt["project_name"], f"{receipt['source_type']} №{receipt['receipt_id']}",
                  receipt["receipt_date"].isoformat() if receipt["receipt_date"] else "",
                  float(receipt["amount"]), receipt["source_type"], receipt["document_type"],
                  receipt["payment_mark"], receipt["source_text"] or f"Повідомлення {receipt['message_id']}"]
        for column, value in enumerate(values, 1):
            cell = detail.cell(index, column, _safe_text(value) if isinstance(value, str) else value)
            cell.alignment = Alignment(vertical="top", wrap_text=column in (1, 5, 6, 8))
            cell.border = Border(bottom=thin_blue)
        detail.cell(index, 4).number_format = money_format
    widths = [32, 24, 15, 18, 24, 24, 20, 72]
    for column, width in enumerate(widths, 1):
        detail.column_dimensions[chr(64 + column)].width = width
    detail.freeze_panes = "A2"
    if receipts:
        table = Table(displayName="ParsedReceipts", ref=f"A1:H{len(receipts) + 1}")
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True,
                                              showColumnStripes=False, showFirstColumn=False,
                                              showLastColumn=False)
        detail.add_table(table)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _safe_text(value: str) -> str:
    """Prevent message-provided strings from being interpreted as Excel formulas."""
    if value[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + value
    return value
