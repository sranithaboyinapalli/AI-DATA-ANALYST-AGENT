import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import AnalysisHistory, Dataset
from schemas import HistoryItem, HistoryListResponse

router = APIRouter(prefix="/api/history", tags=["History"])


@router.get("", response_model=HistoryListResponse)
def list_history(
    dataset_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    """Retrieve saved analysis history items, optionally filtered by dataset."""
    query = (
        db.query(AnalysisHistory, Dataset.file_name)
        .join(Dataset, AnalysisHistory.dataset_id == Dataset.id)
    )
    if dataset_id is not None:
        query = query.filter(AnalysisHistory.dataset_id == dataset_id)

    rows = query.order_by(AnalysisHistory.created_at.desc(), AnalysisHistory.id.desc()).all()

    items = []
    for history_row, dataset_name in rows:
        try:
            parsed_result = json.loads(history_row.result_json)
        except json.JSONDecodeError:
            parsed_result = {}

        items.append(
            HistoryItem(
                id=history_row.id,
                dataset_id=history_row.dataset_id,
                dataset_name=dataset_name,
                question=history_row.user_question,
                short_answer=history_row.short_answer,
                created_at=history_row.created_at,
                result=parsed_result,
            )
        )

    return HistoryListResponse(history=items)


@router.delete("/{history_id}")
def delete_history(history_id: int, db: Session = Depends(get_db)):
    """Delete a single saved analysis history record."""
    record = db.query(AnalysisHistory).filter(AnalysisHistory.id == history_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis history record not found.",
        )

    db.delete(record)
    db.commit()
    return {"message": "History record deleted.", "history_id": history_id}
