import io
from datetime import datetime, timezone
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _build_bar_drawing(chart: Dict[str, Any]) -> Drawing | None:
    """Create a simple ReportLab bar chart when result data has categorical numeric bars."""
    data_points = chart.get("data") or []
    if chart.get("type") not in {"bar", "pie", "line"} or len(data_points) < 2:
        return None

    trimmed = data_points[:8]
    values = []
    labels = []
    for item in trimmed:
        val = item.get("value")
        if isinstance(val, (int, float)):
            values.append(float(val))
            labels.append(str(item.get("label", ""))[:14])

    if len(values) < 2:
        return None

    drawing = Drawing(460, 150)
    bc = VerticalBarChart()
    bc.x = 45
    bc.y = 30
    bc.height = 100
    bc.width = 390
    bc.data = [values]
    bc.strokeColor = colors.HexColor("#cbd5e1")
    bc.valueAxis.valueMin = min(0.0, min(values))
    bc.valueAxis.labels.fontSize = 7
    bc.categoryAxis.categoryNames = labels
    bc.categoryAxis.labels.fontSize = 7
    bc.categoryAxis.labels.angle = 15
    bc.categoryAxis.labels.boxAnchor = "ne"
    bc.bars[0].fillColor = colors.HexColor("#2563eb")
    drawing.add(bc)
    return drawing


def generate_dataset_pdf_report(
    dataset_info: Dict[str, Any],
    columns_info: List[Dict[str, Any]],
    insights: List[Dict[str, str]],
    history_records: List[Dict[str, Any]],
) -> bytes:
    """Build a clean, readable PDF report containing dataset summary, insights, and analyses."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyTextClean",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )

    story: List[Any] = []
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    story.append(Paragraph("AI Data Analyst Agent — Analysis Report", title_style))
    story.append(
        Paragraph(
            f"Dataset: <b>{escape(str(dataset_info['file_name']))}</b> &nbsp;|&nbsp; Generated: {generated_at}",
            subtitle_style,
        )
    )

    # 1. Dataset Overview Table
    story.append(Paragraph("1. Dataset Summary", h2_style))
    summary_data = [
        ["File Name", str(dataset_info["file_name"])],
        ["Total Rows", f"{dataset_info['row_count']:,}"],
        ["Total Columns", str(dataset_info["column_count"])],
        ["Missing Values", f"{dataset_info['total_missing_values']:,}"],
        ["Duplicate Rows", f"{dataset_info['duplicate_rows']:,}"],
    ]
    summary_table = Table(summary_data, colWidths=[1.8 * inch, 4.9 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 8))

    if columns_info:
        col_rows = [["Column", "Detected Type", "Missing Values"]]
        for col in columns_info[:25]:
            col_rows.append(
                [str(col["name"]), str(col["logical_type"]), str(col.get("missing_count", 0))]
            )
        col_table = Table(col_rows, colWidths=[3.0 * inch, 1.8 * inch, 1.9 * inch])
        col_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(col_table)

    # 2. Automated Insights
    story.append(Paragraph("2. Key Dataset Insights", h2_style))
    if insights:
        for ins in insights:
            story.append(
                Paragraph(
                    f"<b>[{escape(str(ins.get('category', 'Insight')))}] {escape(str(ins['title']))}:</b> {escape(str(ins['detail']))}",
                    body_style,
                )
            )
            story.append(Spacer(1, 4))
    else:
        story.append(Paragraph("No automated insights available.", body_style))

    # 3. Analysis History
    story.append(Paragraph("3. Questions Asked &amp; Analysis Results", h2_style))
    if not history_records:
        story.append(
            Paragraph(
                "No natural-language questions have been run on this dataset yet.",
                body_style,
            )
        )
    else:
        for idx, item in enumerate(history_records[:15], start=1):
            story.append(
                Paragraph(
                    f"<b>Q{idx}: {escape(str(item.get('question', '')))}</b>",
                    body_style,
                )
            )
            story.append(Spacer(1, 3))
            story.append(
                Paragraph(
                    f"<b>Answer:</b> {escape(str(item.get('short_answer', '')))}",
                    body_style,
                )
            )
            if item.get("explanation"):
                story.append(
                    Paragraph(f"<b>Explanation:</b> {escape(str(item['explanation']))}", body_style)
                )
            if item.get("method"):
                story.append(
                    Paragraph(f"<i>Method: {escape(str(item['method']))}</i>", body_style)
                )

            table_rows = item.get("table_rows") or []
            if table_rows:
                headers = list(table_rows[0].keys())[:5]
                t_data = [headers]
                for row in table_rows[:8]:
                    t_data.append([str(row.get(h, ""))[:28] for h in headers])
                col_width = (6.7 * inch) / max(1, len(headers))
                res_table = Table(t_data, colWidths=[col_width] * len(headers))
                res_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                            ("PADDING", (0, 0), (-1, -1), 4),
                        ]
                    )
                )
                story.append(Spacer(1, 4))
                story.append(res_table)

            chart_drawing = _build_bar_drawing(item.get("chart") or {})
            if chart_drawing:
                story.append(Spacer(1, 4))
                story.append(chart_drawing)

            story.append(Spacer(1, 10))

    doc.build(story)
    return buffer.getvalue()
