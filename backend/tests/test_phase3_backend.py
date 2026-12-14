import io
import os
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path for imports
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base, engine  # noqa: E402
from main import app  # noqa: E402
from schemas import AnalysisPlan, FilterCondition  # noqa: E402
from services.data_analysis import execute_analysis_plan  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    """Reset SQLite tables cleanly for each test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "gemini_configured" in data


def test_upload_csv_list_detail_and_delete():
    csv_content = (
        "Product,Region,Sales,Order Date\n"
        "Laptop,North,1500,2026-01-05\n"
        "Mouse,South,50,2026-01-08\n"
        "Laptop,North,1500,2026-01-05\n"
        "Monitor,,400,2026-02-10\n"
    )
    with TestClient(app) as client:
        upload_res = client.post(
            "/api/datasets/upload",
            files={"file": ("sales_test.csv", csv_content.encode("utf-8"), "text/csv")},
        )
        assert upload_res.status_code == 201
        uploaded = upload_res.json()
        assert uploaded["file_name"] == "sales_test.csv"
        assert uploaded["row_count"] == 4
        assert uploaded["column_count"] == 4
        assert uploaded["total_missing_values"] == 1
        assert uploaded["duplicate_rows"] == 1
        assert len(uploaded["preview"]) == 4

        dataset_id = uploaded["id"]

        list_res = client.get("/api/datasets")
        assert list_res.status_code == 200
        assert len(list_res.json()["datasets"]) == 1

        detail_res = client.get(f"/api/datasets/{dataset_id}")
        assert detail_res.status_code == 200
        assert detail_res.json()["id"] == dataset_id

        del_res = client.delete(f"/api/datasets/{dataset_id}")
        assert del_res.status_code == 200

        missing_res = client.get(f"/api/datasets/{dataset_id}")
        assert missing_res.status_code == 404


def test_upload_xlsx_works():
    df = pd.DataFrame(
        {
            "Product": ["Keyboard", "Webcam"],
            "Sales": [120.5, 95.0],
        }
    )
    buffer = io.BytesIO()
    df.to_excel(buffer, index=False, engine="openpyxl")
    buffer.seek(0)

    with TestClient(app) as client:
        res = client.post(
            "/api/datasets/upload",
            files={
                "file": (
                    "products.xlsx",
                    buffer.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert res.status_code == 201
        body = res.json()
        assert body["row_count"] == 2
        assert body["column_count"] == 2
        client.delete(f"/api/datasets/{body['id']}")


def test_invalid_upload_rejected():
    with TestClient(app) as client:
        bad_ext = client.post(
            "/api/datasets/upload",
            files={"file": ("notes.txt", b"hello world", "text/plain")},
        )
        assert bad_ext.status_code == 400

        empty_csv = client.post(
            "/api/datasets/upload",
            files={"file": ("empty.csv", b"", "text/csv")},
        )
        assert empty_csv.status_code == 400


def test_pandas_analysis_operations():
    df = pd.DataFrame(
        {
            "Product": ["Laptop", "Mouse", "Laptop", "Monitor", "Headphones", "Mouse"],
            "Region": ["North", "South", "West", "East", "North", "South"],
            "Sales": [2000.0, 40.0, 2500.0, 400.0, 200.0, 60.0],
            "Order Date": [
                "2026-01-10",
                "2026-01-15",
                "2026-02-05",
                "2026-02-20",
                "2026-03-01",
                "2026-03-10",
            ],
        }
    )

    # 1. Group and aggregate top 1
    top_plan = AnalysisPlan(
        operation="group_and_aggregate",
        group_by="Product",
        target_column="Sales",
        aggregation="sum",
        sort_order="descending",
        limit=1,
        chart_type="bar",
    )
    res_top, _ = execute_analysis_plan(df, top_plan)
    assert res_top["table_rows"][0]["Product"] == "Laptop"
    assert res_top["table_rows"][0]["Sum of Sales"] == 4500.0
    assert res_top["chart"].type == "bar"

    # 2. Metric aggregation (mean with filter)
    mean_plan = AnalysisPlan(
        operation="metric_aggregation",
        target_column="Sales",
        aggregation="mean",
        filters=[FilterCondition(column="Region", operator="eq", value="South")],
    )
    res_mean, _ = execute_analysis_plan(df, mean_plan)
    assert res_mean["kpis"][0]["value"] == 50.0

    # 3. Date trend
    trend_plan = AnalysisPlan(
        operation="date_trend",
        date_column="Order Date",
        target_column="Sales",
        aggregation="sum",
        date_granularity="month",
        chart_type="line",
    )
    res_trend, _ = execute_analysis_plan(df, trend_plan)
    assert len(res_trend["table_rows"]) == 3
    assert res_trend["table_rows"][0]["Period"] == "2026-01"
    assert res_trend["chart"].type == "line"
