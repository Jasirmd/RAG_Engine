"""
FastAPI application with endpoints for URL ingestion and querying.

This is the main API server that handles:
- URL ingestion (async via Redis queue)
- Job status checking
- Knowledge base querying
"""
from fastapi import FastAPI, Depends, HTTPException
from fastapi.openapi.utils import get_openapi
from sqlalchemy.orm import Session
from redis import Redis
from rq import Queue

from app.database import get_db, init_db
from app.schemas import (
    IngestURLRequest,
    IngestURLResponse,
    QueryRequest,
    QueryResponse,
    JobStatusResponse,
    Source
)
from app.models import URLIngestion, IngestionStatus
from app.worker import process_url
from app.vector_store import get_vector_store
from config.settings import settings
from sqlalchemy import func

app = FastAPI(
    title="Web-Aware RAG Engine",
    description="Web content ingestion and semantic search API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url=None
)

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    # Remove examples from all schemas
    if "components" in openapi_schema and "schemas" in openapi_schema["components"]:
        for schema_name, schema_def in openapi_schema["components"]["schemas"].items():
            # Remove example field if it exists
            if "example" in schema_def:
                del schema_def["example"]
            # Remove examples from properties
            if "properties" in schema_def:
                for prop_name, prop_def in schema_def["properties"].items():
                    if "example" in prop_def:
                        del prop_def["example"]

    # Remove examples from response content
    for path in openapi_schema["paths"].values():
        for method in path.values():
            if isinstance(method, dict) and "responses" in method:
                for response_code, response_def in method["responses"].items():
                    if "content" in response_def:
                        for content_type, content_def in response_def["content"].items():
                            if "example" in content_def:
                                del content_def["example"]
                            if "examples" in content_def:
                                del content_def["examples"]
                            if "schema" in content_def and "example" in content_def["schema"]:
                                del content_def["schema"]["example"]

    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

# Redis connection and queue for background jobs
redis_conn = Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    decode_responses=True
)
task_queue = Queue('default', connection=redis_conn)


@app.on_event("startup")
def startup_event():
    """Initialize database."""
    init_db()
    print("✅ Database initialized")


@app.get("/")
def read_root():
    """API information."""
    return {
        "message": "Web-Aware RAG Engine API",
        "version": "1.0.0",
        "endpoints": {
            "POST /ingest-url": "Submit a URL for processing",
            "GET /status/{job_id}": "Check ingestion status",
            "POST /query": "Query the knowledge base"
        }
    }


@app.post("/ingest-url", response_model=IngestURLResponse, status_code=202)
async def ingest_url(request: IngestURLRequest, db: Session = Depends(get_db)):
    """
    Submit a URL for asynchronous processing.
    """
    from app.utils import normalize_url
    url_str = normalize_url(str(request.url))

    # Check if URL already exists
    existing = db.query(URLIngestion).filter(URLIngestion.url == url_str).first()
    if existing:
        if existing.status == IngestionStatus.COMPLETED:
            return IngestURLResponse(
                job_id=existing.id,
                status="already_completed",
                message="URL has already been processed successfully"
            )
        elif existing.status in [IngestionStatus.PENDING, IngestionStatus.PROCESSING]:
            return IngestURLResponse(
                job_id=existing.id,
                status=existing.status.value,
                message=f"URL is already being processed (status: {existing.status.value})"
            )

    # Create new ingestion record
    ingestion = URLIngestion(url=url_str, status=IngestionStatus.PENDING)
    db.add(ingestion)
    db.commit()
    db.refresh(ingestion)

    # Queue the job for background processing
    job = task_queue.enqueue(process_url, url_str, ingestion.id)

    return IngestURLResponse(
        job_id=ingestion.id,
        status="accepted",
        message=f"URL queued for processing. Use job_id {ingestion.id} to check status."
    )


@app.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_status(job_id: int, db: Session = Depends(get_db)):
    """
    Check the status of an ingestion job.
    """
    ingestion = db.query(URLIngestion).filter(URLIngestion.id == job_id).first()
    if not ingestion:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobStatusResponse(
        job_id=ingestion.id,
        url=ingestion.url,
        status=ingestion.status.value,
        created_at=ingestion.created_at,
        updated_at=ingestion.updated_at,
        chunk_count=ingestion.chunk_count,
        error_message=ingestion.error_message
    )


@app.post("/query", response_model=QueryResponse)
async def query_knowledge_base(request: QueryRequest, db: Session = Depends(get_db)):
    """
    Query the knowledge base with a question.
    """
    # Check if we have any completed ingestions
    completed_count = db.query(URLIngestion).filter(
        URLIngestion.status == IngestionStatus.COMPLETED
    ).count()

    if completed_count == 0:
        raise HTTPException(
            status_code=400,
            detail="No documents have been ingested yet. Please ingest URLs first using POST /ingest-url"
        )

    # Search vector store for relevant chunks
    vector_store = get_vector_store()
    search_results = vector_store.search(request.question, n_results=request.top_k)

    if not search_results['documents'][0]:
        raise HTTPException(
            status_code=404,
            detail="No relevant information found for your query"
        )

    # Generate answer using LLM
    from app.utils import generate_answer
    answer = generate_answer(request.question, search_results)

    # Format sources for response
    sources = []
    for doc, metadata in zip(
        search_results['documents'][0],
        search_results['metadatas'][0]
    ):
        sources.append(Source(
            chunk=doc[:200] + "..." if len(doc) > 200 else doc,
            url=metadata.get('url', 'Unknown'),
            title=metadata.get('title', 'Unknown')
        ))

    return QueryResponse(
        answer=answer,
        sources=sources,
        confidence="high" if len(sources) >= 3 else "medium"
    )


@app.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """
    Get system statistics.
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
        "total_chunks_stored": int(total_chunks),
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
