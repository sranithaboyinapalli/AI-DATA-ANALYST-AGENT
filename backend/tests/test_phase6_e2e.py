import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from google.genai import types

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base, engine  # noqa: E402
from main import app  # noqa: E402
from schemas import AnalysisPlan  # noqa: E402
from services.ai_service import (  # noqa: E402
    GeminiExplanationSchema,
    GeminiPlanSchema,
    GeminiServiceError,
)
from services.data_analysis import execute_analysis_plan  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_gemini_structured_schemas_compile_with_sdk():
    """Verify Pydantic schemas are accepted by google-genai GenerateContentConfig."""
    plan_cfg = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=GeminiPlanSchema,
    )
    exp_cfg = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=GeminiExplanationSchema,
    )
    assert plan_cfg.response_schema is GeminiPlanSchema
    assert exp_cfg.response_schema is GeminiExplanationSchema


def test_sample_csv_exact_pandas_calculations():
    df = pd.read_csv(PROJECT_ROOT / "sample_data" / "ecommerce_sales.csv")

    # Highest revenue product
    top_prod, _ = execute_analysis_plan(
        df,
        AnalysisPlan(
            operation="group_and_aggregate",
            group_by="Product Name",
            target_column="Sales Amount",
            aggregation="sum",
            sort_order="descending",
            limit=5,
            chart_type="bar",
        ),
    )
    assert top_prod["table_rows"][0]["Product Name"] == "Laptop Pro 15"
    assert top_prod["table_rows"][0]["Sum of Sales Amount"] == 14500.0
    assert len(top_prod["table_rows"]) == 5

    # Lowest sales region
    low_reg, _ = execute_analysis_plan(
        df,
        AnalysisPlan(
            operation="group_and_aggregate",
            group_by="Region",
            target_column="Sales Amount",
            aggregation="sum",
            sort_order="ascending",
            limit=1,
            chart_type="bar",
        ),
    )
    assert low_reg["table_rows"][0]["Region"] == "East"
    assert low_reg["table_rows"][0]["Sum of Sales Amount"] == round(float(df[df["Region"] == "East"]["Sales Amount"].sum()), 4)

    # Average order value
    avg_res, _ = execute_analysis_plan(
        df,
        AnalysisPlan(
            operation="metric_aggregation",
            target_column="Sales Amount",
            aggregation="mean",
        ),
    )
    expected_avg = round(float(df["Sales Amount"].mean()), 4)
    assert avg_res["kpis"][0]["value"] == expected_avg


def test_dirty_excel_upload_missing_duplicates_and_anomalies():
    xlsx_path = PROJECT_ROOT / "sample_data" / "ecommerce_sales_dirty.xlsx"
    xlsx_bytes = xlsx_path.read_bytes()

    with TestClient(app) as client:
        up = client.post(
            "/api/datasets/upload",
            files={
                "file": (
                    "ecommerce_sales_dirty.xlsx",
                    xlsx_bytes,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert up.status_code == 201
        meta = up.json()
        assert meta["row_count"] == 31
        assert meta["total_missing_values"] == 3
        assert meta["duplicate_rows"] == 1
        assert len(meta["preview"]) == 10

        ds_id = meta["id"]
        df = pd.read_excel(xlsx_path, engine="openpyxl")

        # Missing values check
        missing_res, _ = execute_analysis_plan(df, AnalysisPlan(operation="missing_values"))
        assert missing_res["kpis"][0]["value"] == 3

        # Duplicate check
        dup_res, _ = execute_analysis_plan(df, AnalysisPlan(operation="duplicates"))
        assert dup_res["kpis"][0]["value"] == 1

        # Anomaly detection catches 25000.0 Enterprise Server spike
        anom_res, _ = execute_analysis_plan(
            df, AnalysisPlan(operation="anomaly_detection", target_column="Sales Amount")
        )
        assert anom_res["kpis"][0]["value"] >= 1
        assert any(r["Product Name"] == "Enterprise Server" for r in anom_res["table_rows"])

        client.delete(f"/api/datasets/{ds_id}")


def test_corrupted_and_headers_only_uploads_rejected():
    with TestClient(app) as client:
        headers_only = client.post(
            "/api/datasets/upload",
            files={"file": ("headers_only.csv", b"Product,Sales\n", "text/csv")},
        )
        assert headers_only.status_code == 400

        corrupt_xlsx = client.post(
            "/api/datasets/upload",
            files={
                "file": (
                    "corrupt.xlsx",
                    b"not a real zip or xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert corrupt_xlsx.status_code == 400


def test_gemini_api_failure_does_not_crash_app(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-do-not-leak")
    csv_bytes = b"Product,Sales\nLaptop,1000\nMouse,50\n"

    with TestClient(app) as client:
        ds_id = client.post(
            "/api/datasets/upload",
            files={"file": ("sales.csv", csv_bytes, "text/csv")},
        ).json()["id"]

        # 1. Rate-limit / API error during planning returns clean 502 without leaking key
        with patch(
            "routes.analysis_routes.generate_and_validate_plan",
            side_effect=GeminiServiceError("Gemini API rate limit reached. Please wait a moment and try again."),
        ):
            res = client.post(
                "/api/analysis/ask",
                json={"dataset_id": ds_id, "question": "Top product?"},
            )
            assert res.status_code == 502
            assert "rate limit" in res.json()["detail"].lower()
            assert "test-fake-key" not in res.text

        # 2. Failure during explanation still returns deterministic Pandas metrics
        plan = AnalysisPlan(
            operation="metric_aggregation",
            target_column="Sales",
            aggregation="sum",
        )
        with (
            patch("routes.analysis_routes.generate_and_validate_plan", return_value=plan),
            patch(
                "services.ai_service._call_gemini_structured",
                side_effect=GeminiServiceError("Transient error"),
            ),
        ):
            res2 = client.post(
                "/api/analysis/ask",
                json={"dataset_id": ds_id, "question": "Total sales?"},
            )
            assert res2.status_code == 200
            body = res2.json()
            assert body["kpis"][0]["value"] == 1050
            assert "1050" in body["short_answer"]

        client.delete(f"/api/datasets/{ds_id}")
