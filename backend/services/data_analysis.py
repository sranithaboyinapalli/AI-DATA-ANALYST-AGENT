from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from schemas import AnalysisPlan, ChartPayload, FilterCondition
from services.chart_service import build_chart_payload
from services.file_service import is_groupable_category, to_python_value


def _resolve_column_name(df: pd.DataFrame, candidate: Optional[str]) -> Optional[str]:
    """Match a column name cleanly (exact match first, then case-insensitive)."""
    if not candidate:
        return None
    if candidate in df.columns:
        return candidate
    lowered = candidate.strip().lower()
    for col in df.columns:
        if col.strip().lower() == lowered:
            return col
    return None


def _apply_filters(df: pd.DataFrame, filters: List[FilterCondition]) -> pd.DataFrame:
    """Apply validated filter conditions safely without eval/exec."""
    filtered = df.copy()
    for cond in filters:
        col_name = _resolve_column_name(filtered, cond.column)
        if not col_name:
            raise ValueError(f"Filter column '{cond.column}' does not exist in this dataset.")

        series = filtered[col_name]
        op = cond.operator
        val = cond.value

        if op == "contains":
            filtered = filtered[
                series.astype(str).str.contains(str(val), case=False, na=False)
            ]
        elif op in {"gt", "gte", "lt", "lte"}:
            numeric_series = pd.to_numeric(series, errors="coerce")
            try:
                num_val = float(val)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Filter value '{val}' must be numeric for '{op}'.") from exc

            if op == "gt":
                filtered = filtered[numeric_series > num_val]
            elif op == "gte":
                filtered = filtered[numeric_series >= num_val]
            elif op == "lt":
                filtered = filtered[numeric_series < num_val]
            elif op == "lte":
                filtered = filtered[numeric_series <= num_val]
        elif op in {"eq", "neq"}:
            if pd.api.types.is_numeric_dtype(series):
                try:
                    num_val = float(val)
                    mask = series == num_val
                except (TypeError, ValueError):
                    mask = series.astype(str).str.lower() == str(val).strip().lower()
            else:
                mask = series.astype(str).str.strip().str.lower() == str(val).strip().lower()

            filtered = filtered[mask if op == "eq" else ~mask]

    return filtered


def _compute_series_agg(series: pd.Series, agg: str) -> Any:
    """Run a single supported aggregation on a Pandas Series."""
    if agg == "count":
        return int(series.dropna().shape[0])

    numeric = pd.to_numeric(series, errors="coerce").dropna()
    if numeric.empty:
        raise ValueError(f"Column '{series.name}' has no valid numeric values for '{agg}'.")

    if agg == "sum":
        return to_python_value(numeric.sum())
    if agg == "mean":
        return to_python_value(numeric.mean())
    if agg == "min":
        return to_python_value(numeric.min())
    if agg == "max":
        return to_python_value(numeric.max())
    if agg == "median":
        return to_python_value(numeric.median())

    raise ValueError(f"Unsupported aggregation: {agg}")


def run_metric_aggregation(df: pd.DataFrame, plan: AnalysisPlan) -> Dict[str, Any]:
    """Calculate a single overall metric (sum, average, count, min, max, median)."""
    agg = plan.aggregation or "count"
    target_col = _resolve_column_name(df, plan.target_column)

    if agg == "count" and not target_col:
        value = int(len(df))
        label = "Total Records"
    else:
        if not target_col:
            raise ValueError("Please specify a valid target column for this calculation.")
        value = _compute_series_agg(df[target_col], agg)
        label = f"{agg.title()} of {target_col}"

    return {
        "kpis": [
            {"label": label, "value": value},
            {"label": "Rows Analyzed", "value": int(len(df))},
        ],
        "table_rows": [],
        "chart": ChartPayload(type="none"),
        "method": f"Pandas {agg} calculation" + (f" on '{target_col}'" if target_col else ""),
    }


def run_group_and_aggregate(df: pd.DataFrame, plan: AnalysisPlan) -> Dict[str, Any]:
    """Group rows by a categorical column, aggregate, sort, and return top/bottom N."""
    group_col = _resolve_column_name(df, plan.group_by)
    if not group_col:
        raise ValueError(f"Group-by column '{plan.group_by}' was not found in the dataset.")

    agg = plan.aggregation or "sum"
    target_col = _resolve_column_name(df, plan.target_column)

    working = df.copy()
    include_percentage = False
    if agg == "count":
        # Count records per category using groupby().size() regardless of whether an ID column was supplied
        grouped = (
            working.groupby(group_col, dropna=False)
            .size()
            .reset_index(name="Count")
        )
        metric_col_label = "Count"
        total_records = int(grouped["Count"].sum())
        grouped["Percentage (%)"] = (
            (grouped["Count"] / total_records * 100).round(2) if total_records > 0 else 0.0
        )
        include_percentage = True
    else:
        if not target_col:
            raise ValueError("A numeric target column is required for grouped aggregation.")
        working[target_col] = pd.to_numeric(working[target_col], errors="coerce")
        working = working.dropna(subset=[target_col])
        if working.empty:
            raise ValueError(f"Column '{target_col}' has no numeric values to aggregate.")

        metric_col_label = f"{agg.title()} of {target_col}"
        grouped = (
            working.groupby(group_col, dropna=False)[target_col]
            .agg(agg)
            .reset_index(name=metric_col_label)
        )

    ascending = plan.sort_order == "ascending"
    grouped = grouped.sort_values(by=metric_col_label, ascending=ascending)
    limit = plan.limit or 10
    limited = grouped.head(limit)

    table_rows = []
    for _, row in limited.iterrows():
        entry = {
            group_col: to_python_value(row[group_col]) or "Unknown",
            metric_col_label: to_python_value(row[metric_col_label]),
        }
        if include_percentage:
            entry["Percentage (%)"] = to_python_value(row["Percentage (%)"])
        table_rows.append(entry)

    kpis = []
    if table_rows:
        top_row = table_rows[0]
        kpis.append({"label": f"Top Result ({group_col})", "value": top_row[group_col]})
        kpis.append({"label": metric_col_label, "value": top_row[metric_col_label]})
        if include_percentage:
            kpis.append({"label": "Total Records", "value": int(grouped["Count"].sum())})

    requested_chart = plan.chart_type if plan.chart_type in {"bar", "pie"} else "bar"
    chart = build_chart_payload(
        requested_type=requested_chart,
        rows=table_rows,
        x_key=group_col,
        y_key=metric_col_label,
        title=plan.chart_title or f"{metric_col_label} by {group_col}",
        y_label=metric_col_label,
    )

    method_desc = (
        f"Pandas groupby('{group_col}').size() record count and percentage share"
        if include_percentage
        else f"Pandas groupby('{group_col}') with {agg}('{target_col or 'rows'}')"
    )

    return {
        "kpis": kpis,
        "table_rows": table_rows,
        "chart": chart,
        "method": method_desc,
    }


def run_date_trend(df: pd.DataFrame, plan: AnalysisPlan) -> Dict[str, Any]:
    """Group records by day/month/quarter/year and calculate trend values."""
    date_col = _resolve_column_name(df, plan.date_column)
    if not date_col:
        raise ValueError(f"Date column '{plan.date_column}' was not found in the dataset.")

    agg = plan.aggregation or "sum"
    target_col = _resolve_column_name(df, plan.target_column)
    granularity = plan.date_granularity or "month"

    working = df.copy()
    try:
        working["_parsed_date"] = pd.to_datetime(working[date_col], errors="coerce", format="mixed")
    except TypeError:
        working["_parsed_date"] = pd.to_datetime(working[date_col], errors="coerce")

    working = working.dropna(subset=["_parsed_date"])
    if working.empty:
        raise ValueError(f"Column '{date_col}' does not contain valid date values.")

    if granularity == "day":
        working["_period"] = working["_parsed_date"].dt.strftime("%Y-%m-%d")
    elif granularity == "quarter":
        working["_period"] = working["_parsed_date"].dt.to_period("Q").astype(str)
    elif granularity == "year":
        working["_period"] = working["_parsed_date"].dt.strftime("%Y")
    else:
        working["_period"] = working["_parsed_date"].dt.strftime("%Y-%m")

    if agg == "count":
        grouped = working.groupby("_period").size().reset_index(name="Count")
        metric_col_label = "Count"
    else:
        if not target_col:
            raise ValueError("A numeric target column is required for trend analysis.")
        working[target_col] = pd.to_numeric(working[target_col], errors="coerce")
        working = working.dropna(subset=[target_col])
        if working.empty:
            raise ValueError(f"Column '{target_col}' has no numeric values for trend analysis.")
        metric_col_label = f"{agg.title()} of {target_col}"
        grouped = (
            working.groupby("_period")[target_col]
            .agg(agg)
            .reset_index(name=metric_col_label)
        )

    grouped = grouped.sort_values(by="_period", ascending=True)

    table_rows = [
        {
            "Period": str(row["_period"]),
            metric_col_label: to_python_value(row[metric_col_label]),
        }
        for _, row in grouped.iterrows()
    ]

    kpis = [{"label": f"Total {granularity.title()}s", "value": len(table_rows)}]
    if table_rows:
        highest = max(table_rows, key=lambda r: r[metric_col_label] or 0)
        lowest = min(table_rows, key=lambda r: r[metric_col_label] or 0)
        kpis.append({"label": "Peak Period", "value": f"{highest['Period']} ({highest[metric_col_label]})"})
        kpis.append({"label": "Lowest Period", "value": f"{lowest['Period']} ({lowest[metric_col_label]})"})

    chart = build_chart_payload(
        requested_type="line",
        rows=table_rows,
        x_key="Period",
        y_key=metric_col_label,
        title=plan.chart_title or f"{granularity.title()}ly {metric_col_label}",
        y_label=metric_col_label,
    )

    return {
        "kpis": kpis,
        "table_rows": table_rows,
        "chart": chart,
        "method": f"Pandas datetime resampling ({granularity}) on '{date_col}' with {agg}",
    }


def run_filter_records(df: pd.DataFrame, plan: AnalysisPlan) -> Dict[str, Any]:
    """Return filtered and optionally sorted records."""
    working = df.copy()
    target_col = _resolve_column_name(working, plan.target_column)
    if target_col and target_col in working.columns:
        ascending = plan.sort_order == "ascending"
        working = working.sort_values(by=target_col, ascending=ascending)

    limit = plan.limit or 10
    limited = working.head(limit)
    table_rows = [
        {col: to_python_value(row[col]) for col in limited.columns}
        for _, row in limited.iterrows()
    ]

    return {
        "kpis": [{"label": "Matching Rows", "value": int(len(df))}],
        "table_rows": table_rows,
        "chart": ChartPayload(type="none"),
        "method": "Pandas row filtering and sorting",
    }


def run_missing_values_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    """Analyze missing values across every column."""
    total_rows = max(1, len(df))
    rows = []
    for col in df.columns:
        missing = int(df[col].isna().sum())
        rows.append(
            {
                "Column": col,
                "Missing Count": missing,
                "Missing %": round((missing / total_rows) * 100, 2),
            }
        )
    rows.sort(key=lambda r: r["Missing Count"], reverse=True)
    total_missing = sum(r["Missing Count"] for r in rows)

    non_zero_rows = [r for r in rows if r["Missing Count"] > 0]
    chart = build_chart_payload(
        requested_type="bar" if non_zero_rows else "none",
        rows=non_zero_rows,
        x_key="Column",
        y_key="Missing Count",
        title="Missing Values by Column",
        y_label="Missing Count",
    )

    return {
        "kpis": [
            {"label": "Total Missing Cells", "value": total_missing},
            {"label": "Columns With Missing Data", "value": len(non_zero_rows)},
        ],
        "table_rows": rows,
        "chart": chart,
        "method": "Pandas isna().sum() column completeness audit",
    }


def run_duplicate_analysis(df: pd.DataFrame) -> Dict[str, Any]:
    """Identify duplicate rows in the dataset."""
    dup_mask = df.duplicated(keep=False)
    exact_dup_count = int(df.duplicated().sum())
    sample_dups = df[dup_mask].head(10)

    table_rows = [
        {col: to_python_value(row[col]) for col in sample_dups.columns}
        for _, row in sample_dups.iterrows()
    ]

    return {
        "kpis": [
            {"label": "Duplicate Rows", "value": exact_dup_count},
            {"label": "Total Rows", "value": int(len(df))},
        ],
        "table_rows": table_rows,
        "chart": ChartPayload(type="none"),
        "method": "Pandas duplicated() record check",
    }


def run_anomaly_detection(df: pd.DataFrame, plan: AnalysisPlan) -> Dict[str, Any]:
    """Detect statistical outliers/unusual changes using Z-score and IQR on a numeric column."""
    target_col = _resolve_column_name(df, plan.target_column)
    if not target_col:
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if not numeric_cols:
            raise ValueError("No numeric column found for anomaly detection.")
        target_col = numeric_cols[0]

    series = pd.to_numeric(df[target_col], errors="coerce")
    valid = series.dropna()
    if len(valid) < 4:
        raise ValueError(f"Not enough numeric records in '{target_col}' to detect anomalies.")

    mean_val = float(valid.mean())
    std_val = float(valid.std(ddof=0))
    q1 = float(valid.quantile(0.25))
    q3 = float(valid.quantile(0.75))
    iqr = q3 - q1
    lower_iqr = q1 - 1.5 * iqr
    upper_iqr = q3 + 1.5 * iqr

    working = df.copy()
    working["_num"] = series
    if std_val > 0:
        working["_z"] = (working["_num"] - mean_val) / std_val
        anomalies = working[(working["_z"].abs() >= 2.0) | (working["_num"] < lower_iqr) | (working["_num"] > upper_iqr)]
    else:
        anomalies = working.iloc[0:0]

    anomalies = anomalies.head(15)
    display_cols = [c for c in df.columns][:6]
    table_rows = [
        {col: to_python_value(row[col]) for col in display_cols}
        for _, row in anomalies.iterrows()
    ]

    return {
        "kpis": [
            {"label": "Anomalies Found", "value": int(len(anomalies))},
            {"label": f"Mean ({target_col})", "value": to_python_value(mean_val)},
            {"label": "Upper IQR Threshold", "value": to_python_value(upper_iqr)},
        ],
        "table_rows": table_rows,
        "chart": ChartPayload(type="none"),
        "method": f"Pandas Z-score (>= 2.0 std) & IQR (1.5x) outlier check on '{target_col}'",
    }


def run_summary_statistics(df: pd.DataFrame, plan: AnalysisPlan) -> Dict[str, Any]:
    """Compute descriptive summary statistics for numeric columns."""
    target_col = _resolve_column_name(df, plan.target_column)
    if target_col:
        numeric_cols = [target_col]
    else:
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()

    if not numeric_cols:
        raise ValueError("No numeric columns available for summary statistics.")

    rows = []
    for col in numeric_cols[:10]:
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        if vals.empty:
            continue
        rows.append(
            {
                "Column": col,
                "Count": int(len(vals)),
                "Mean": to_python_value(vals.mean()),
                "Min": to_python_value(vals.min()),
                "Median": to_python_value(vals.median()),
                "Max": to_python_value(vals.max()),
            }
        )

    return {
        "kpis": [{"label": "Numeric Columns Summarized", "value": len(rows)}],
        "table_rows": rows,
        "chart": ChartPayload(type="none"),
        "method": "Pandas descriptive statistics (mean, min, median, max)",
    }


def generate_dataset_insights(df: pd.DataFrame, columns_info: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Compute real, data-backed insights from the uploaded DataFrame."""
    insights: List[Dict[str, str]] = []

    numeric_cols = [c["name"] for c in columns_info if c.get("logical_type") == "numeric"]
    cat_cols = [c["name"] for c in columns_info if is_groupable_category(c, len(df))]
    date_cols = [c["name"] for c in columns_info if c.get("logical_type") == "datetime"]

    primary_num = numeric_cols[0] if numeric_cols else None

    # 1. Top & bottom category performers
    if primary_num and cat_cols:
        working = df.copy()
        working[primary_num] = pd.to_numeric(working[primary_num], errors="coerce")
        working = working.dropna(subset=[primary_num])

        if not working.empty:
            first_cat = cat_cols[0]
            grouped = working.groupby(first_cat, dropna=False)[primary_num].sum().sort_values(ascending=False)
            if not grouped.empty:
                top_name = str(grouped.index[0])
                top_val = to_python_value(grouped.iloc[0])
                insights.append(
                    {
                        "category": "Top Performer",
                        "title": f"Highest {primary_num} by {first_cat}",
                        "detail": f"{top_name} leads with a total {primary_num} of {top_val:,.2f}."
                        if isinstance(top_val, (int, float))
                        else f"{top_name} leads in {primary_num}.",
                    }
                )

            if len(cat_cols) > 1:
                second_cat = cat_cols[1]
                grouped2 = working.groupby(second_cat, dropna=False)[primary_num].sum().sort_values(ascending=True)
                if not grouped2.empty:
                    low_name = str(grouped2.index[0])
                    low_val = to_python_value(grouped2.iloc[0])
                    insights.append(
                        {
                            "category": "Lowest Segment",
                            "title": f"Lowest {primary_num} by {second_cat}",
                            "detail": f"{low_name} recorded the lowest total {primary_num} at {low_val:,.2f}."
                            if isinstance(low_val, (int, float))
                            else f"{low_name} has the lowest {primary_num}.",
                        }
                    )

    # 2. Monthly trend highlight
    if primary_num and date_cols:
        date_col = date_cols[0]
        working = df.copy()
        try:
            working["_dt"] = pd.to_datetime(working[date_col], errors="coerce", format="mixed")
        except TypeError:
            working["_dt"] = pd.to_datetime(working[date_col], errors="coerce")
        working[primary_num] = pd.to_numeric(working[primary_num], errors="coerce")
        working = working.dropna(subset=["_dt", primary_num])

        if not working.empty:
            working["_month"] = working["_dt"].dt.strftime("%Y-%m")
            monthly = working.groupby("_month")[primary_num].sum().sort_index()
            if len(monthly) >= 2:
                peak_month = str(monthly.idxmax())
                peak_val = to_python_value(monthly.max())
                pct_changes = monthly.pct_change().dropna()
                if not pct_changes.empty:
                    biggest_idx = str(pct_changes.abs().idxmax())
                    biggest_pct = round(float(pct_changes.loc[biggest_idx]) * 100, 1)
                    direction = "rose" if biggest_pct >= 0 else "dropped"
                    insights.append(
                        {
                            "category": "Monthly Trend",
                            "title": f"Peak in {peak_month}",
                            "detail": (
                                f"Monthly {primary_num} peaked at {peak_val:,.2f} in {peak_month}; "
                                f"largest shift occurred in {biggest_idx} ({direction} {abs(biggest_pct)}%)."
                            ),
                        }
                    )

    # 3. Data quality summary
    total_missing = int(df.isna().sum().sum())
    dup_count = int(df.duplicated().sum())
    if total_missing > 0 or dup_count > 0:
        insights.append(
            {
                "category": "Data Quality",
                "title": "Data Cleaning Opportunities",
                "detail": f"Detected {total_missing} missing cells and {dup_count} duplicate rows across {len(df)} records.",
            }
        )
    else:
        insights.append(
            {
                "category": "Data Quality",
                "title": "Clean Dataset Detected",
                "detail": f"All {len(df)} rows across {len(df.columns)} columns have 0 missing values and 0 duplicates.",
            }
        )

    # 4. Overall numeric average if fewer than 3 insights so far
    if primary_num and len(insights) < 3:
        vals = pd.to_numeric(df[primary_num], errors="coerce").dropna()
        if not vals.empty:
            avg_val = to_python_value(vals.mean())
            total_val = to_python_value(vals.sum())
            insights.append(
                {
                    "category": "Numeric Summary",
                    "title": f"{primary_num} Overview",
                    "detail": f"Total {primary_num} is {total_val:,.2f} with an average of {avg_val:,.2f} per valid row.",
                }
            )

    return insights[:6]


def run_linear_forecast(
    df: pd.DataFrame,
    date_column: str,
    target_column: str,
    periods: int,
) -> Dict[str, Any]:
    """
    Generate a simple monthly linear-trend forecast using NumPy polyfit.
    Clearly labeled as an estimate based on historical trend.
    """
    resolved_date = _resolve_column_name(df, date_column)
    resolved_target = _resolve_column_name(df, target_column)
    if not resolved_date:
        raise ValueError(f"Date column '{date_column}' not found in dataset.")
    if not resolved_target:
        raise ValueError(f"Target column '{target_column}' not found in dataset.")

    working = df.copy()
    try:
        working["_dt"] = pd.to_datetime(working[resolved_date], errors="coerce", format="mixed")
    except TypeError:
        working["_dt"] = pd.to_datetime(working[resolved_date], errors="coerce")

    working[resolved_target] = pd.to_numeric(working[resolved_target], errors="coerce")
    working = working.dropna(subset=["_dt", resolved_target])
    if working.empty:
        raise ValueError("No valid date and numeric value pairs found for forecasting.")

    working["_period"] = working["_dt"].dt.to_period("M")
    monthly = working.groupby("_period")[resolved_target].sum().sort_index()

    if len(monthly) < 3:
        raise ValueError(
            f"At least 3 monthly periods are required to compute a trend estimate (found {len(monthly)})."
        )

    x = np.arange(len(monthly), dtype=float)
    y = monthly.values.astype(float)
    slope, intercept = np.polyfit(x, y, 1)
    all_non_negative = bool(np.all(y >= 0))

    chart_data: List[Dict[str, Any]] = []
    last_period = monthly.index[-1]
    last_actual_val = round(float(y[-1]), 2)

    for idx, (period, val) in enumerate(monthly.items()):
        point: Dict[str, Any] = {
            "label": str(period),
            "actual": round(float(val), 2),
            "forecast": last_actual_val if idx == len(monthly) - 1 else None,
        }
        chart_data.append(point)

    forecast_rows: List[Dict[str, Any]] = []
    for step in range(1, periods + 1):
        future_period = str(last_period + step)
        raw_pred = float(slope * (len(monthly) - 1 + step) + intercept)
        if all_non_negative:
            raw_pred = max(0.0, raw_pred)
        pred_val = round(raw_pred, 2)
        chart_data.append(
            {
                "label": future_period,
                "actual": None,
                "forecast": pred_val,
            }
        )
        forecast_rows.append({"period": future_period, "predicted_value": pred_val})

    chart = ChartPayload(
        type="forecast",
        title=f"Historical & Estimated {resolved_target} ({periods}-Month Linear Trend)",
        x_key="label",
        y_key="actual",
        y_label=resolved_target,
        data=chart_data,
    )

    return {
        "date_column": resolved_date,
        "target_column": resolved_target,
        "periods": periods,
        "method": "Linear Trend Regression (NumPy ordinary least squares)",
        "disclaimer": (
            "Estimate only: forecasted numbers extrapolate past monthly linear trends "
            "and are not guaranteed future outcomes."
        ),
        "chart": chart,
        "forecast_rows": forecast_rows,
    }


def execute_analysis_plan(df: pd.DataFrame, plan: AnalysisPlan) -> Tuple[Dict[str, Any], AnalysisPlan]:
    """Validate and execute a structured AnalysisPlan strictly via Pandas helper functions."""
    if not plan.is_supported or plan.operation == "unsupported":
        reason = plan.unsupported_reason or "This question cannot be answered from the available columns."
        raise ValueError(reason)

    filtered_df = _apply_filters(df, plan.filters) if plan.filters else df
    if filtered_df.empty:
        raise ValueError("No rows matched the requested filter conditions.")

    op = plan.operation
    if op == "metric_aggregation":
        result = run_metric_aggregation(filtered_df, plan)
    elif op == "group_and_aggregate":
        result = run_group_and_aggregate(filtered_df, plan)
    elif op == "date_trend":
        result = run_date_trend(filtered_df, plan)
    elif op == "filter_records":
        result = run_filter_records(filtered_df, plan)
    elif op == "missing_values":
        result = run_missing_values_analysis(filtered_df)
    elif op == "duplicates":
        result = run_duplicate_analysis(filtered_df)
    elif op == "anomaly_detection":
        result = run_anomaly_detection(filtered_df, plan)
    elif op == "summary_statistics":
        result = run_summary_statistics(filtered_df, plan)
    else:
        raise ValueError(f"Unsupported analysis operation: {op}")

    return result, plan
