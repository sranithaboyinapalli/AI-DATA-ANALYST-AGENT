import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from database import get_db
from models import AnalysisHistory, Dataset
from schemas import DatasetDetail, DatasetListResponse, DatasetSummary, InsightsResponse
from services.data_analysis import generate_dataset_insights
from services.file_service import (
    delete_uploaded_file,
    inspect_dataframe,
    read_dataframe_from_path,
    safe_resolve_upload_path,
    save_and_validate_upload,
)
from services.report_service import generate_dataset_pdf_report

router = APIRouter(prefix="/api/datasets", tags=["Datasets"])


@router.post("/upload", response_model=DatasetDetail, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a CSV or Excel dataset, validate it with Pandas, inspect columns, and store metadata."""
    raw_bytes = await file.read()
    try:
        saved_path, df = save_and_validate_upload(file.filename or "", raw_bytes)
        inspection = inspect_dataframe(df)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process the uploaded file.",
        ) from exc

    record = Dataset(
        file_name=file.filename or saved_path.name,
        file_path=str(saved_path),
        file_size_bytes=len(raw_bytes),
        row_count=inspection["row_count"],
        column_count=inspection["column_count"],
        total_missing_values=inspection["total_missing_values"],
        duplicate_rows=inspection["duplicate_rows"],
        columns_json=json.dumps(inspection["columns"]),
        suggested_questions_json=json.dumps(inspection["suggested_questions"]),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return DatasetDetail(
        id=record.id,
        file_name=record.file_name,
        row_count=record.row_count,
        column_count=record.column_count,
        total_missing_values=record.total_missing_values,
        duplicate_rows=record.duplicate_rows,
        upload_date=record.upload_date,
        columns=inspection["columns"],
        preview=inspection["preview"],
        suggested_questions=inspection["suggested_questions"],
    )


@router.get("", response_model=DatasetListResponse)
def list_datasets(db: Session = Depends(get_db)):
    """List all uploaded datasets ordered from newest to oldest."""
    records = db.query(Dataset).order_by(Dataset.upload_date.desc(), Dataset.id.desc()).all()
    summaries = [
        DatasetSummary(
            id=r.id,
            file_name=r.file_name,
            row_count=r.row_count,
            column_count=r.column_count,
            total_missing_values=r.total_missing_values,
            duplicate_rows=r.duplicate_rows,
            upload_date=r.upload_date,
        )
        for r in records
    ]
    return DatasetListResponse(datasets=summaries)


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset_detail(dataset_id: int, db: Session = Depends(get_db)):
    """Return metadata, column profiles, and a 10-row preview for a specific dataset."""
    record = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    try:
        safe_path = safe_resolve_upload_path(record.file_path)
        df = read_dataframe_from_path(safe_path)
        inspection = inspect_dataframe(df)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return DatasetDetail(
        id=record.id,
        file_name=record.file_name,
        row_count=record.row_count,
        column_count=record.column_count,
        total_missing_values=record.total_missing_values,
        duplicate_rows=record.duplicate_rows,
        upload_date=record.upload_date,
        columns=inspection["columns"],
        preview=inspection["preview"],
        suggested_questions=inspection["suggested_questions"],
    )


@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: int, db: Session = Depends(get_db)):
    """Delete a dataset record, its history/conversations, and its stored file."""
    record = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    file_path = record.file_path
    db.delete(record)
    db.commit()
    delete_uploaded_file(file_path)
    return {"message": "Dataset deleted successfully.", "dataset_id": dataset_id}


@router.get("/{dataset_id}/insights", response_model=InsightsResponse)
def get_dataset_insights(dataset_id: int, db: Session = Depends(get_db)):
    """Compute automated data-backed insights for the selected dataset."""
    record = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    try:
        safe_path = safe_resolve_upload_path(record.file_path)
        df = read_dataframe_from_path(safe_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        columns_info = json.loads(record.columns_json)
    except json.JSONDecodeError:
        columns_info = []

    insights = generate_dataset_insights(df, columns_info)
    return InsightsResponse(dataset_id=dataset_id, insights=insights)


@router.get("/{dataset_id}/report")
def download_dataset_report(dataset_id: int, db: Session = Depends(get_db)):
    """Generate and stream a downloadable PDF report for the dataset and its analyses."""
    record = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    try:
        safe_path = safe_resolve_upload_path(record.file_path)
        df = read_dataframe_from_path(safe_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        columns_info = json.loads(record.columns_json)
    except json.JSONDecodeError:
        columns_info = []

    insights = generate_dataset_insights(df, columns_info)

    history_rows = (
        db.query(AnalysisHistory)
        .filter(AnalysisHistory.dataset_id == dataset_id)
        .order_by(AnalysisHistory.created_at.desc(), AnalysisHistory.id.desc())
        .all()
    )
    parsed_history = []
    for h in history_rows:
        try:
            parsed_history.append(json.loads(h.result_json))
        except json.JSONDecodeError:
            parsed_history.append(
                {"question": h.user_question, "short_answer": h.short_answer}
            )

    dataset_info = {
        "file_name": record.file_name,
        "row_count": record.row_count,
        "column_count": record.column_count,
        "total_missing_values": record.total_missing_values,
        "duplicate_rows": record.duplicate_rows,
    }
    pdf_bytes = generate_dataset_pdf_report(
        dataset_info=dataset_info,
        columns_info=columns_info,
        insights=insights,
        history_records=parsed_history,
    )

    stem = Path(record.file_name).stem.replace('"', "") or "dataset"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{stem}_analysis_report.pdf"'
        },
    )
