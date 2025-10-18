"""
SQLAlchemy database models for tracking URL ingestion status.
"""
from sqlalchemy import Column, String, Integer, DateTime, Enum, Text
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import enum

Base = declarative_base()


class IngestionStatus(str, enum.Enum):
    """Status enum for URL ingestion jobs."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class URLIngestion(Base):
    """
    Model to track URL ingestion jobs.

    Stores metadata about each URL being processed, including its
    current status, timestamps, and any errors that occurred.
    """
    __tablename__ = "url_ingestions"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String, unique=True, index=True)
    status = Column(Enum(IngestionStatus), default=IngestionStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    error_message = Column(Text, nullable=True)
    chunk_count = Column(Integer, default=0)
    title = Column(String, nullable=True)

    def __repr__(self):
        return f"<URLIngestion(id={self.id}, url={self.url}, status={self.status})>"
