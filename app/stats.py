"""
Simple statistics endpoint to show system status.
Optional: Use this in demo to show database contents.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models import URLIngestion, IngestionStatus

router = APIRouter()


@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """
    Get system statistics.
    Shows total ingestions, status breakdown, and chunk counts.
    """
    total = db.query(URLIngestion).count()

    status_counts = db.query(
        URLIngestion.status,
        func.count(URLIngestion.id)
    ).group_by(URLIngestion.status).all()

    total_chunks = db.query(
        func.sum(URLIngestion.chunk_count)
    ).scalar() or 0

    recent = db.query(URLIngestion).order_by(
        URLIngestion.created_at.desc()
    ).limit(5).all()

    return {
        "total_urls_ingested": total,
        "total_chunks_stored": total_chunks,
        "status_breakdown": {
            status.value: count for status, count in status_counts
        },
        "recent_ingestions": [
            {
                "id": r.id,
                "url": r.url,
                "status": r.status.value,
                "chunk_count": r.chunk_count,
                "title": r.title
            }
            for r in recent
        ]
    }
