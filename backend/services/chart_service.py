from typing import Any, Dict, List, Optional
from schemas import ChartPayload


def build_chart_payload(
    requested_type: str,
    rows: List[Dict[str, Any]],
    x_key: str,
    y_key: str,
    title: Optional[str] = None,
    y_label: Optional[str] = None,
) -> ChartPayload:
    """
    Build a clean Recharts-ready payload, avoiding charts when data is unsuitable
    (for example: empty results, single values, or pie charts with too many slices).
    """
    if not rows or requested_type == "none":
        return ChartPayload(type="none")

    if len(rows) < 2 and requested_type in {"line", "pie"}:
        return ChartPayload(type="none")

    chart_type = requested_type
    # Pie charts become unreadable with too many categories; fall back to bar chart
    if chart_type == "pie" and len(rows) > 8:
        chart_type = "bar"

    # Cap chart points to keep visuals clean and readable
    trimmed_rows = rows[:24] if chart_type == "line" else rows[:15]

    chart_data: List[Dict[str, Any]] = []
    for item in trimmed_rows:
        x_val = item.get(x_key)
        y_val = item.get(y_key)
        if x_val is None or y_val is None:
            continue
        chart_data.append({
            "label": str(x_val),
            "value": float(y_val) if isinstance(y_val, (int, float)) else y_val,
        })

    if not chart_data:
        return ChartPayload(type="none")

    return ChartPayload(
        type=chart_type,
        title=title,
        x_key="label",
        y_key="value",
        y_label=y_label or y_key,
        data=chart_data,
    )
