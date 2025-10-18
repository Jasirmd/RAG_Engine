"""
Pydantic schemas for request/response validation.
Provides automatic validation and API documentation.
"""
from pydantic import BaseModel, HttpUrl
from typing import Optional, List
from datetime import datetime


class IngestURLRequest(BaseModel):
    """Request schema for URL ingestion."""
    url: HttpUrl


class IngestURLResponse(BaseModel):
    """Response schema for URL ingestion."""
    job_id: int
    status: str
    message: str


class QueryRequest(BaseModel):
    """Request schema for knowledge base queries."""
    question: str
    top_k: Optional[int] = 10


class Source(BaseModel):
    """Schema for a source document chunk."""
    chunk: str
    url: str
    title: str


class QueryResponse(BaseModel):
    """Response schema for queries with answer and sources."""
    answer: str
    sources: List[Source]
    confidence: Optional[str] = None


class JobStatusResponse(BaseModel):
    """Response schema for job status checks."""
    job_id: int
    url: str
    status: str
    created_at: datetime
    updated_at: datetime
    chunk_count: int
    error_message: Optional[str] = None
