import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import AnalysisHistory, ConversationMessage, Dataset
from schemas import AnalysisResponse, AskQuestionRequest, ForecastRequest, ForecastResponse
from services.ai_service import (
    GeminiNotConfiguredError,
    GeminiServiceError,
    generate_and_validate_plan,
    generate_explanation,
)
from services.data_analysis import execute_analysis_plan, run_linear_forecast
from services.file_service import read_dataframe_from_path, safe_resolve_upload_path

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


@router.post("/ask", response_model=AnalysisResponse)
def ask_question(payload: AskQuestionRequest, db: Session = Depends(get_db)):
    """
    Execute the AI Data Analyst workflow:
    1. Load dataset & per-dataset conversation history.
    2. Ask Gemini for a structured AnalysisPlan.
    3. Validate the plan and run deterministic Pandas calculations.
    4. Ask Gemini to explain the calculated numbers.
    5. Save to SQLite history and conversation context.
    """
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    try:
        safe_path = safe_resolve_upload_path(dataset.file_path)
        df = read_dataframe_from_path(safe_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        columns_info = json.loads(dataset.columns_json)
    except json.JSONDecodeError:
        columns_info = []

    # Strictly scope conversation context to this dataset_id
    recent_msgs = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.dataset_id == dataset.id)
        .order_by(ConversationMessage.id.asc())
        .all()
    )
    history_turns = [
        {
            "role": m.role,
            "message": m.message,
            "plan_json": m.plan_json,
        }
        for m in recent_msgs[-10:]
    ]

    try:
        plan = generate_and_validate_plan(
            question=payload.question,
            file_name=dataset.file_name,
            row_count=dataset.row_count,
            columns_info=columns_info,
            history_turns=history_turns,
        )
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    # Handle unsupported questions gracefully without pretending an analysis succeeded
    if not plan.is_supported or plan.operation == "unsupported":
        reason = (
            plan.unsupported_reason
            or "The uploaded dataset does not contain the columns needed to answer this question."
        )
        return AnalysisResponse(
            history_id=None,
            dataset_id=dataset.id,
            dataset_name=dataset.file_name,
            question=payload.question,
            short_answer=f"Cannot answer from this dataset: {reason}",
            explanation=(
                "No calculations were executed because this question requires data or operations "
                "not available in the current dataset."
            ),
            kpis=[],
            table_rows=[],
            findings=[reason],
            method="Plan validation (unsupported query)",
        )

    try:
        calculated, validated_plan = execute_analysis_plan(df, plan)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    narrative = generate_explanation(
        question=payload.question,
        plan=validated_plan,
        calculated_result=calculated,
    )

    response_obj = AnalysisResponse(
        dataset_id=dataset.id,
        dataset_name=dataset.file_name,
        question=payload.question,
        short_answer=narrative.short_answer,
        explanation=narrative.explanation,
        kpis=calculated.get("kpis", []),
        table_rows=calculated.get("table_rows", []),
        chart=calculated.get("chart"),
        findings=narrative.findings,
        method=calculated.get("method", "Pandas analysis"),
    )

    # Save history record and per-dataset conversation turns
    history_record = AnalysisHistory(
        dataset_id=dataset.id,
        user_question=payload.question,
        short_answer=narrative.short_answer,
        result_json=response_obj.model_dump_json(),
    )
    db.add(history_record)

    db.add(
        ConversationMessage(
            dataset_id=dataset.id,
            role="user",
            message=payload.question,
            plan_json=None,
        )
    )
    db.add(
        ConversationMessage(
            dataset_id=dataset.id,
            role="assistant",
            message=narrative.short_answer,
            plan_json=validated_plan.model_dump_json(),
        )
    )
    db.commit()
    db.refresh(history_record)

    response_obj.history_id = history_record.id
    response_obj.created_at = history_record.created_at
    # Update stored result JSON so reopened history items carry history_id & created_at
    history_record.result_json = response_obj.model_dump_json()
    db.commit()

    return response_obj


@router.post("/forecast", response_model=ForecastResponse)
def forecast_metric(payload: ForecastRequest, db: Session = Depends(get_db)):
    """Generate a basic linear-trend forecast for a numeric column over a date column."""
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    try:
        safe_path = safe_resolve_upload_path(dataset.file_path)
        df = read_dataframe_from_path(safe_path)
        forecast_data = run_linear_forecast(
            df=df,
            date_column=payload.date_column,
            target_column=payload.target_column,
            periods=payload.periods,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return ForecastResponse(
        dataset_id=dataset.id,
        **forecast_data,
    )
