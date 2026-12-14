import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base, engine  # noqa: E402
from main import app  # noqa: E402
from schemas import AnalysisPlan, FilterCondition  # noqa: E402
from services.ai_service import (  # noqa: E402
    GeminiExplanationSchema,
    GeminiNotConfiguredError,
    GeminiPlanSchema,
    generate_and_validate_plan,
    validate_plan_against_columns,
)


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


SAMPLE_COLUMNS = [
    {"name": "Product Name", "logical_type": "categorical", "missing_count": 0},
    {"name": "Sales Amount", "logical_type": "numeric", "missing_count": 0},
    {"name": "Region", "logical_type": "categorical", "missing_count": 0},
    {"name": "Order Date", "logical_type": "datetime", "missing_count": 0},
]


def test_plan_validation_rejects_bad_columns_and_types():
    bad_col_plan = AnalysisPlan(
        operation="group_and_aggregate",
        group_by="NonExistentCol",
        target_column="Sales Amount",
        aggregation="sum",
    )
    ok, err, _ = validate_plan_against_columns(bad_col_plan, SAMPLE_COLUMNS)
    assert not ok
    assert "NonExistentCol" in err

    bad_type_plan = AnalysisPlan(
        operation="metric_aggregation",
        target_column="Region",
        aggregation="mean",
    )
    ok2, err2, _ = validate_plan_against_columns(bad_type_plan, SAMPLE_COLUMNS)
    assert not ok2
    assert "non-numeric" in err2

    # Case-insensitive normalization works
    case_plan = AnalysisPlan(
        operation="group_and_aggregate",
        group_by="product name",
        target_column="sales amount",
        aggregation="sum",
    )
    ok3, _, normalized = validate_plan_against_columns(case_plan, SAMPLE_COLUMNS)
    assert ok3
    assert normalized.group_by == "Product Name"
    assert normalized.target_column == "Sales Amount"


def test_plan_self_repair_on_validation_error():
    first_bad = GeminiPlanSchema(
        is_supported=True,
        operation="group_and_aggregate",
        group_by="Product",
        target_column="Sales Amount",
        aggregation="sum",
    )
    second_good = GeminiPlanSchema(
        is_supported=True,
        operation="group_and_aggregate",
        group_by="Product Name",
        target_column="Sales Amount",
        aggregation="sum",
        limit=1,
        chart_type="bar",
    )

    with patch(
        "services.ai_service._call_gemini_structured",
        side_effect=[first_bad, second_good],
    ) as mock_call:
        plan = generate_and_validate_plan(
            question="Which product generated the highest revenue?",
            file_name="sales.csv",
            row_count=10,
            columns_info=SAMPLE_COLUMNS,
            history_turns=[],
            client=object(),
        )

    assert mock_call.call_count == 2
    assert plan.group_by == "Product Name"
    assert plan.limit == 1


def test_missing_gemini_key_returns_503(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    csv_bytes = b"Product Name,Sales Amount\nLaptop,1500\nMouse,50\n"

    with TestClient(app) as client:
        up = client.post(
            "/api/datasets/upload",
            files={"file": ("test.csv", csv_bytes, "text/csv")},
        )
        ds_id = up.json()["id"]

        res = client.post(
            "/api/analysis/ask",
            json={"dataset_id": ds_id, "question": "Which product had highest sales?"},
        )
        assert res.status_code == 503
        assert "GEMINI_API_KEY" in res.json()["detail"]

        client.delete(f"/api/datasets/{ds_id}")


def test_full_ask_pipeline_with_followup_and_dataset_isolation():
    csv1 = (
        "Product Name,Sales Amount,Order Date\n"
        "Laptop Pro,2000,2026-01-05\n"
        "Laptop Pro,3000,2026-02-05\n"
        "Mouse,100,2026-01-10\n"
    ).encode("utf-8")
    csv2 = b"Employee,Salary\nAlice,90000\nBob,80000\n"

    plan_q1 = AnalysisPlan(
        operation="group_and_aggregate",
        group_by="Product Name",
        target_column="Sales Amount",
        aggregation="sum",
        sort_order="descending",
        limit=1,
        chart_type="bar",
    )
    exp_q1 = GeminiExplanationSchema(
        short_answer="Laptop Pro generated the highest sales at 5000.",
        explanation="Grouping Sales Amount by Product Name shows Laptop Pro leads with 5000 total.",
        findings=["Laptop Pro total sales: 5000"],
    )

    plan_q2 = AnalysisPlan(
        operation="date_trend",
        date_column="Order Date",
        target_column="Sales Amount",
        aggregation="sum",
        date_granularity="month",
        filters=[FilterCondition(column="Product Name", operator="eq", value="Laptop Pro")],
        chart_type="line",
    )
    exp_q2 = GeminiExplanationSchema(
        short_answer="Laptop Pro sales increased from 2000 in 2026-01 to 3000 in 2026-02.",
        explanation="Filtered to Laptop Pro and grouped by month.",
        findings=["2026-01: 2000", "2026-02: 3000"],
    )

    captured_history_lengths = []

    def fake_plan(question, file_name, row_count, columns_info, history_turns):
        captured_history_lengths.append((file_name, len(history_turns)))
        if "monthly" in question.lower():
            return plan_q2
        return plan_q1

    with TestClient(app) as client:
        ds1 = client.post(
            "/api/datasets/upload",
            files={"file": ("ds1.csv", csv1, "text/csv")},
        ).json()["id"]
        ds2 = client.post(
            "/api/datasets/upload",
            files={"file": ("ds2.csv", csv2, "text/csv")},
        ).json()["id"]

        with (
            patch("routes.analysis_routes.generate_and_validate_plan", side_effect=fake_plan),
            patch(
                "routes.analysis_routes.generate_explanation",
                side_effect=[exp_q1, exp_q2],
            ),
        ):
            r1 = client.post(
                "/api/analysis/ask",
                json={"dataset_id": ds1, "question": "Which product had the highest sales?"},
            )
            assert r1.status_code == 200
            body1 = r1.json()
            assert body1["table_rows"][0]["Product Name"] == "Laptop Pro"
            assert body1["table_rows"][0]["Sum of Sales Amount"] == 5000.0
            assert body1["history_id"] is not None

            # Follow-up on ds1 receives ds1 conversation history (2 turns)
            r2 = client.post(
                "/api/analysis/ask",
                json={"dataset_id": ds1, "question": "What about its monthly performance?"},
            )
            assert r2.status_code == 200
            body2 = r2.json()
            assert body2["chart"]["type"] == "line"
            assert len(body2["table_rows"]) == 2
            assert body2["table_rows"][1]["Sum of Sales Amount"] == 3000.0

        # Dataset 2 must have 0 history turns (no leakage from ds1)
        with (
            patch(
                "routes.analysis_routes.generate_and_validate_plan",
                side_effect=lambda **kwargs: (
                    captured_history_lengths.append((kwargs["file_name"], len(kwargs["history_turns"])))
                    or AnalysisPlan(is_supported=False, operation="unsupported", unsupported_reason="No product column")
                ),
            ),
        ):
            r3 = client.post(
                "/api/analysis/ask",
                json={"dataset_id": ds2, "question": "Which product had highest sales?"},
            )
            assert r3.status_code == 200
            assert "Cannot answer" in r3.json()["short_answer"]

        assert captured_history_lengths[0] == ("ds1.csv", 0)
        assert captured_history_lengths[1] == ("ds1.csv", 2)
        assert captured_history_lengths[2] == ("ds2.csv", 0)

        # History endpoint saved both ds1 analyses
        hist = client.get("/api/history").json()["history"]
        assert len(hist) == 2

        client.delete(f"/api/datasets/{ds1}")
        client.delete(f"/api/datasets/{ds2}")
