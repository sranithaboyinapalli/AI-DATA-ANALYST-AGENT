import sys
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from schemas import AnalysisPlan  # noqa: E402
from services.ai_service import validate_plan_against_columns  # noqa: E402
from services.data_analysis import execute_analysis_plan  # noqa: E402


def _build_sample_orders_df():
    return pd.DataFrame(
        {
            "Order_ID": ["ORD-001", "ORD-002", "ORD-003", "ORD-004", "ORD-005"],
            "Customer_ID": ["CUST-1", "CUST-2", "CUST-3", "CUST-4", "CUST-5"],
            "Product": ["Laptop", "Mouse", "Laptop", "Monitor", "Mouse"],
            "Region": ["Mumbai", "Pune", "Mumbai", "Delhi", "Pune"],
            "Payment_Method": ["UPI", "COD", "UPI", "Net Banking", "UPI"],
            "Order_Status": ["Delivered", "Delivered", "Returned", "Delivered", "Cancelled"],
            "Quantity": [1, 2, 1, 3, 2],
            "Revenue": [50000.0, 1000.0, 50000.0, 45000.0, 1000.0],
            "Order_Date": [
                "2025-01-10",
                "2025-01-15",
                "2025-02-05",
                "2025-02-20",
                "2025-03-01",
            ],
        }
    )


def test_categorical_distribution_counts_and_percentages():
    df = _build_sample_orders_df()

    # Even if target_column='Order_ID' is present with aggregation='count', it must count rows cleanly
    plan = AnalysisPlan(
        operation="group_and_aggregate",
        group_by="Order_Status",
        target_column="Order_ID",
        aggregation="count",
        sort_order="descending",
        limit=10,
        chart_type="pie",
    )
    res, _ = execute_analysis_plan(df, plan)

    assert res["chart"].type == "pie"
    assert res["kpis"][-1]["value"] == 5
    rows_by_status = {r["Order_Status"]: r for r in res["table_rows"]}
    assert rows_by_status["Delivered"]["Count"] == 3
    assert rows_by_status["Delivered"]["Percentage (%)"] == 60.0
    assert rows_by_status["Returned"]["Count"] == 1
    assert rows_by_status["Returned"]["Percentage (%)"] == 20.0
    assert rows_by_status["Cancelled"]["Count"] == 1
    assert rows_by_status["Cancelled"]["Percentage (%)"] == 20.0


def test_distribution_for_payment_method_region_and_product():
    df = _build_sample_orders_df()
    for col in ("Payment_Method", "Region", "Product"):
        plan = AnalysisPlan(
            operation="group_and_aggregate",
            group_by=col,
            target_column=None,
            aggregation="count",
            chart_type="pie",
        )
        res, _ = execute_analysis_plan(df, plan)
        total_count = sum(r["Count"] for r in res["table_rows"])
        total_pct = round(sum(r["Percentage (%)"] for r in res["table_rows"]), 1)
        assert total_count == 5
        assert total_pct == 100.0


def test_validation_blocks_sum_or_mean_on_id_columns():
    cols = [
        {"name": "Order_ID", "logical_type": "categorical", "unique_count": 500},
        {"name": "Customer_ID", "logical_type": "numeric", "unique_count": 500},
        {"name": "Order_Status", "logical_type": "categorical", "unique_count": 3},
        {"name": "Revenue", "logical_type": "numeric", "unique_count": 400},
    ]

    bad_order_id_plan = AnalysisPlan(
        operation="group_and_aggregate",
        group_by="Order_Status",
        target_column="Order_ID",
        aggregation="sum",
    )
    ok, err, _ = validate_plan_against_columns(bad_order_id_plan, cols, total_rows=500)
    assert not ok
    assert "ID column" in err

    bad_cust_id_plan = AnalysisPlan(
        operation="metric_aggregation",
        target_column="Customer_ID",
        aggregation="mean",
    )
    ok2, err2, _ = validate_plan_against_columns(bad_cust_id_plan, cols, total_rows=500)
    assert not ok2
    assert "ID column" in err2

    # Valid count plan clears ID target_column cleanly
    count_plan = AnalysisPlan(
        operation="group_and_aggregate",
        group_by="Order_Status",
        target_column="Order_ID",
        aggregation="count",
        chart_type="pie",
    )
    ok3, _, normalized = validate_plan_against_columns(count_plan, cols, total_rows=500)
    assert ok3
    assert normalized.target_column is None


def test_date_trend_count_with_id_target_column():
    df = _build_sample_orders_df()
    plan = AnalysisPlan(
        operation="date_trend",
        date_column="Order_Date",
        target_column="Order_ID",
        aggregation="count",
        date_granularity="month",
        chart_type="line",
    )
    res, _ = execute_analysis_plan(df, plan)
    assert len(res["table_rows"]) == 3
    assert res["table_rows"][0]["Count"] == 2
