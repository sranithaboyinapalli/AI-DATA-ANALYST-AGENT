from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ColumnInfo(BaseModel):
    name: str
    dtype: str
    logical_type: Literal["numeric", "datetime", "categorical"]
    missing_count: int
    unique_count: int = 0
    sample_values: List[str] = Field(default_factory=list)


class DatasetSummary(BaseModel):
    id: int
    file_name: str
    row_count: int
    column_count: int
    total_missing_values: int
    duplicate_rows: int
    upload_date: datetime


class DatasetDetail(DatasetSummary):
    columns: List[ColumnInfo]
    preview: List[Dict[str, Any]]
    suggested_questions: List[str] = Field(default_factory=list)


class DatasetListResponse(BaseModel):
    datasets: List[DatasetSummary]


class FilterCondition(BaseModel):
    column: str
    operator: Literal["eq", "neq", "gt", "gte", "lt", "lte", "contains"]
    value: Any


class AnalysisPlan(BaseModel):
    """Structured analysis plan produced by Gemini and validated before running Pandas."""

    is_supported: bool = True
    unsupported_reason: Optional[str] = None
    operation: Literal[
        "metric_aggregation",
        "group_and_aggregate",
        "date_trend",
        "filter_records",
        "missing_values",
        "duplicates",
        "anomaly_detection",
        "summary_statistics",
        "unsupported",
    ] = "unsupported"
    target_column: Optional[str] = None
    group_by: Optional[str] = None
    aggregation: Optional[Literal["sum", "mean", "count", "min", "max", "median"]] = "sum"
    date_column: Optional[str] = None
    date_granularity: Optional[Literal["day", "month", "quarter", "year"]] = "month"
    filters: List[FilterCondition] = Field(default_factory=list)
    sort_order: Literal["ascending", "descending"] = "descending"
    limit: Optional[int] = Field(default=10, ge=1, le=50)
    chart_type: Literal["bar", "line", "pie", "none"] = "none"
    chart_title: Optional[str] = None


class AskQuestionRequest(BaseModel):
    dataset_id: int
    question: str = Field(..., min_length=2, max_length=1000)


class ForecastRequest(BaseModel):
    dataset_id: int
    date_column: str
    target_column: str
    periods: int = Field(default=3, ge=1, le=24)


class KPIItem(BaseModel):
    label: str
    value: Any


class ChartPayload(BaseModel):
    type: Literal["bar", "line", "pie", "forecast", "none"] = "none"
    title: Optional[str] = None
    x_key: str = "label"
    y_key: str = "value"
    y_label: Optional[str] = None
    data: List[Dict[str, Any]] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    history_id: Optional[int] = None
    dataset_id: int
    dataset_name: str
    question: str
    short_answer: str
    explanation: str
    kpis: List[KPIItem] = Field(default_factory=list)
    table_rows: List[Dict[str, Any]] = Field(default_factory=list)
    chart: ChartPayload = Field(default_factory=ChartPayload)
    findings: List[str] = Field(default_factory=list)
    method: str
    created_at: Optional[datetime] = None


class HistoryItem(BaseModel):
    id: int
    dataset_id: int
    dataset_name: str
    question: str
    short_answer: str
    created_at: datetime
    result: Dict[str, Any]


class HistoryListResponse(BaseModel):
    history: List[HistoryItem]


class InsightItem(BaseModel):
    category: str
    title: str
    detail: str


class InsightsResponse(BaseModel):
    dataset_id: int
    insights: List[InsightItem]


class ForecastResponse(BaseModel):
    dataset_id: int
    date_column: str
    target_column: str
    periods: int
    method: str
    disclaimer: str
    chart: ChartPayload
    forecast_rows: List[Dict[str, Any]]
