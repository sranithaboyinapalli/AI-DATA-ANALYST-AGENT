from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from database import Base


def utc_now():
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class Dataset(Base):
    """Stores metadata for each uploaded CSV or Excel dataset."""

    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, index=True)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    row_count = Column(Integer, nullable=False, default=0)
    column_count = Column(Integer, nullable=False, default=0)
    total_missing_values = Column(Integer, nullable=False, default=0)
    duplicate_rows = Column(Integer, nullable=False, default=0)
    columns_json = Column(Text, nullable=False, default="[]")
    suggested_questions_json = Column(Text, nullable=False, default="[]")
    upload_date = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    history_items = relationship(
        "AnalysisHistory",
        back_populates="dataset",
        cascade="all, delete-orphan",
    )
    conversation_messages = relationship(
        "ConversationMessage",
        back_populates="dataset",
        cascade="all, delete-orphan",
    )


class AnalysisHistory(Base):
    """Stores each user question and the calculated analysis result."""

    __tablename__ = "analysis_history"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    user_question = Column(Text, nullable=False)
    short_answer = Column(Text, nullable=False)
    result_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    dataset = relationship("Dataset", back_populates="history_items")


class ConversationMessage(Base):
    """Stores per-dataset chat turns so follow-up questions keep isolated context."""

    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(20), nullable=False)  # 'user' or 'assistant'
    message = Column(Text, nullable=False)
    plan_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    dataset = relationship("Dataset", back_populates="conversation_messages")
