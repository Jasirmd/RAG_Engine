"""
Background worker for processing URLs asynchronously.

This module runs as a separate process via RQ (Redis Queue) and handles
the actual work of fetching, chunking, and storing web content.
"""
from app.database import SessionLocal
from app.models import URLIngestion, IngestionStatus
from app.vector_store import get_vector_store
from app.utils import fetch_web_content, chunk_text
import traceback
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def process_url(url: str, ingestion_id: int):
    """
    Background worker function to process a URL.

    This function performs the following steps:
    1. Fetch and clean web content
    2. Chunk the text into manageable pieces
    3. Generate embeddings and store in vector DB
    4. Update ingestion status in metadata DB

    Args:
        url: URL to process
        ingestion_id: ID of the ingestion record in the database

    Note:
        This function is called asynchronously by the RQ worker.
        All errors are caught and logged to the database.
    """
    db = SessionLocal()

    try:
        logger.info(f"🔄 Starting processing for URL: {url} (job_id: {ingestion_id})")

        # Update status to processing
        ingestion = db.query(URLIngestion).filter(URLIngestion.id == ingestion_id).first()
        if not ingestion:
            logger.error(f"❌ Ingestion record {ingestion_id} not found")
            return

        ingestion.status = IngestionStatus.PROCESSING
        db.commit()

        # Fetch content
        logger.info(f"📥 Fetching content from {url}")
        content_data = fetch_web_content(url)

        # Update title
        ingestion.title = content_data['title']
        db.commit()
        logger.info(f"📄 Fetched content with title: {content_data['title']}")

        # Chunk text
        chunks = chunk_text(content_data['content'], chunk_size=800, overlap=100)
        logger.info(f"✂️  Created {len(chunks)} chunks")

        if not chunks:
            raise ValueError("No content chunks generated from URL")

        # Prepare for vector store
        ids = [f"{ingestion_id}_{i}" for i in range(len(chunks))]
        metadatas = [{
            "url": url,
            "title": content_data['title'],
            "chunk_index": i,
            "ingestion_id": ingestion_id
        } for i in range(len(chunks))]

        # Store in vector database
        logger.info(f"💾 Storing {len(chunks)} chunks in vector database")
        vector_store = get_vector_store()
        vector_store.add_documents(chunks, metadatas, ids)

        # Update status to completed
        ingestion.status = IngestionStatus.COMPLETED
        ingestion.chunk_count = len(chunks)
        db.commit()

        logger.info(f"✅ Successfully processed URL: {url} (job_id: {ingestion_id})")

    except Exception as e:
        # Update status to failed
        logger.error(f"❌ Error processing URL {url}: {str(e)}")
        logger.error(traceback.format_exc())

        ingestion = db.query(URLIngestion).filter(URLIngestion.id == ingestion_id).first()
        if ingestion:
            ingestion.status = IngestionStatus.FAILED
            ingestion.error_message = str(e)[:500]  # Limit error message length
            db.commit()

    finally:
        db.close()
