import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base, engine  # noqa: E402
from main import app  # noqa: E402
from schemas import AnalysisPlan  # noqa: E402
from services.ai_service import GeminiExplanationSchema  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_insights_forecast_history_delete_and_pdf_report():
    sample_csv = (PROJECT_ROOT / "sample_data" / "ecommerce_sales.csv").read_bytes()

    with TestClient(app) as client:
        up = client.post(
            "/api/datasets/upload",
            files={"file": ("ecommerce_sales.csv", sample_csv, "text/csv")},
        )
        assert up.status_code == 201
        ds_id = up.json()["id"]

        # 1. Automated dataset insights
        insights_res = client.get(f"/api/datasets/{ds_id}/insights")
        assert insights_res.status_code == 200
        insights = insights_res.json()["insights"]
        assert len(insights) >= 3
        assert any("Laptop Pro 15" in item["detail"] for item in insights)

        # 2. Linear trend forecasting
        forecast_res = client.post(
            "/api/analysis/forecast",
            json={
                "dataset_id": ds_id,
                "date_column": "Order Date",
                "target_column": "Sales Amount",
                "periods": 3,
            },
        )
        assert forecast_res.status_code == 200
        forecast_data = forecast_res.json()
        assert forecast_data["chart"]["type"] == "forecast"
        assert len(forecast_data["forecast_rows"]) == 3
        assert "Estimate only" in forecast_data["disclaimer"]
        assert forecast_data["forecast_rows"][0]["period"] == "2026-07"

        # 3. Save an analysis with '&' and '<' characters to verify PDF XML escaping
        plan = AnalysisPlan(
            operation="group_and_aggregate",
            group_by="Region",
            target_column="Sales Amount",
            aggregation="sum",
            sort_order="descending",
            limit=4,
            chart_type="bar",
        )
        exp = GeminiExplanationSchema(
            short_answer="North & West lead sales (< 10000 gap).",
            explanation="Grouped Sales Amount by Region.",
            findings=["North is highest"],
        )
        with (
            patch("routes.analysis_routes.generate_and_validate_plan", return_value=plan),
            patch("routes.analysis_routes.generate_explanation", return_value=exp),
        ):
            ask_res = client.post(
                "/api/analysis/ask",
                json={"dataset_id": ds_id, "question": "Sales by Region & where < top?"},
            )
            assert ask_res.status_code == 200
            history_id = ask_res.json()["history_id"]

        # 4. PDF report download
        pdf_res = client.get(f"/api/datasets/{ds_id}/report")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-")
        assert len(pdf_res.content) > 1000

        # 5. History delete
        del_hist = client.delete(f"/api/history/{history_id}")
        assert del_hist.status_code == 200
        assert client.get("/api/history").json()["history"] == []

        client.delete(f"/api/datasets/{ds_id}")


def test_forecast_rejects_insufficient_months():
    csv_short = b"Date,Sales\n2026-01-01,100\n2026-02-01,150\n"
    with TestClient(app) as client:
        ds_id = client.post(
            "/api/datasets/upload",
            files={"file": ("short.csv", csv_short, "text/csv")},
        ).json()["id"]

        res = client.post(
            "/api/analysis/forecast",
            json={
                "dataset_id": ds_id,
                "date_column": "Date",
                "target_column": "Sales",
                "periods": 3,
            },
        )
        assert res.status_code == 400
        assert "At least 3 monthly periods" in res.json()["detail"]

        client.delete(f"/api/datasets/{ds_id}")
