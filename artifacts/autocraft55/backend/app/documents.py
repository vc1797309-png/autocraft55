from __future__ import annotations

import io
import os
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _font_name() -> str:
    candidates = [
        os.environ.get("AUTOCRAFT_PDF_FONT"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            if "AutoCraftSans" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("AutoCraftSans", candidate))
            return "AutoCraftSans"
    raise RuntimeError(
        "A Cyrillic-capable PDF font was not found. Install DejaVu Sans or set AUTOCRAFT_PDF_FONT."
    )


def _money(value: int) -> str:
    return f"{value:,.0f} ₽".replace(",", " ")


def work_order_pdf(
    *,
    order: dict,
    estimate: dict,
    inspection: dict | None,
    document_title: str,
) -> bytes:
    font = _font_name()
    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=44,
        bottomMargin=44,
        title=f"{document_title} {order['number']}",
        author="AutoCraft 55",
    )
    styles = getSampleStyleSheet()
    styles["Title"].fontName = font
    styles["Title"].fontSize = 20
    styles["Title"].textColor = colors.HexColor("#22292d")
    styles["Normal"].fontName = font
    styles["Normal"].fontSize = 9
    styles["Normal"].leading = 14
    styles["Heading2"].fontName = font
    styles["Heading2"].fontSize = 12
    styles["Heading2"].textColor = colors.HexColor("#a65835")

    story: list[object] = [
        Paragraph("AUTOCRAFT 55 · ОМСК", styles["Normal"]),
        Spacer(1, 16),
        Paragraph(escape(document_title), styles["Title"]),
        Spacer(1, 8),
        Paragraph(f"Заказ-наряд: {escape(order['number'])}", styles["Normal"]),
        Spacer(1, 18),
    ]
    customer_rows = [
        ["Клиент", order["clientName"]],
        ["Телефон", order.get("clientPhone") or "—"],
        ["Автомобиль", f"{order['vehicleMake']} {order['vehicleModel']}"],
        ["Регистрационный номер", order.get("plate") or "не указан"],
        ["Статус", order["statusLabel"]],
        ["Пробег при приёмке", f"{inspection['odometer']:,} км".replace(",", " ") if inspection else "не указан"],
        ["Уровень топлива", f"{inspection['fuelPercent']}%" if inspection else "не указан"],
    ]
    customer_table = Table(
        [[escape(str(left)), escape(str(right))] for left, right in customer_rows],
        colWidths=[148, 355],
        hAlign="LEFT",
    )
    customer_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#687176")),
                ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#22292d")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f7f7f4")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#e0e3df")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.extend([customer_table, Spacer(1, 20), Paragraph("Работы и материалы", styles["Heading2"])])

    rows = [["Наименование", "Кол-во", "Цена", "Сумма"]]
    for item in estimate["items"]:
        if item["approvalStatus"] == "declined":
            state = " · отклонено"
        elif item["approvalStatus"] == "pending":
            state = " · ожидает согласования"
        else:
            state = ""
        rows.append(
            [
                escape(item["name"] + state),
                f"{item['quantity']:g}",
                _money(item["unitPrice"]),
                _money(item["subtotal"]),
            ]
        )
    if len(rows) == 1:
        rows.append(["Состав сметы не заполнен", "—", "—", "—"])
    table = Table(rows, colWidths=[258, 58, 86, 101], repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#394146")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8ddda")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f7f4")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.extend([table, Spacer(1, 12)])

    totals = [
        ["Подытог", _money(estimate["subtotal"])],
        [f"Скидка · {estimate['discountPercent']:g}%", f"− {_money(estimate['discountAmount'])}"],
        ["Итого к оплате", _money(estimate["total"])],
    ]
    total_table = Table([[escape(label), escape(value)] for label, value in totals], colWidths=[402, 101], hAlign="LEFT")
    total_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("LINEABOVE", (0, -1), (-1, -1), 1.2, colors.HexColor("#a65835")),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.HexColor("#22292d")),
                ("FONTSIZE", (0, -1), (-1, -1), 11),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([total_table, Spacer(1, 20)])
    damage = inspection.get("damage", []) if inspection else []
    story.append(Paragraph("Отметки повреждений при осмотре", styles["Heading2"]))
    if damage:
        severity_labels = {
            "minor": "Незначительное",
            "medium": "Среднее",
            "major": "Серьёзное",
        }
        damage_rows: list[list[object]] = [
            [
                Paragraph("Деталь", styles["Normal"]),
                Paragraph("Уровень", styles["Normal"]),
                Paragraph("Описание", styles["Normal"]),
            ]
        ]
        for mark in damage:
            damage_rows.append(
                [
                    Paragraph(escape(str(mark.get("part") or "—")), styles["Normal"]),
                    Paragraph(
                        severity_labels.get(str(mark.get("severity")), "Не указан"),
                        styles["Normal"],
                    ),
                    Paragraph(
                        escape(str(mark.get("description") or "Описание не заполнено.")),
                        styles["Normal"],
                    ),
                ]
            )
        damage_table = Table(
            damage_rows,
            colWidths=[142, 100, 261],
            repeatRows=1,
            hAlign="LEFT",
        )
        damage_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), font),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eceeea")),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8ddda")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.extend([damage_table, Spacer(1, 12)])
    else:
        story.extend(
            [
                Paragraph("Повреждений не отмечено.", styles["Normal"]),
                Spacer(1, 12),
            ]
        )
    if inspection and inspection["conditionNotes"]:
        story.extend(
            [
                Paragraph("Состояние при приёмке", styles["Heading2"]),
                Paragraph(escape(inspection["conditionNotes"]), styles["Normal"]),
                Spacer(1, 12),
            ]
        )
    story.append(
        Paragraph(
            "Документ сформирован системой AutoCraft 55. Условия и перечень дополнительных работ "
            "подтверждаются клиентом отдельно; согласование в этой демо-системе не является оплатой.",
            styles["Normal"],
        )
    )
    story.extend([Spacer(1, 28), Paragraph("Клиент ____________________     Представитель сервиса ____________________", styles["Normal"])])
    doc.build(story)
    return output.getvalue()
