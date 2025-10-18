# Web-Aware RAG Engine

A production-ready **Retrieval-Augmented Generation (RAG)** system that asynchronously ingests web content and enables semantic search with LLM-powered, grounded answers.

## 🎯 Overview

This system allows users to:
1. **Ingest URLs** asynchronously for background processing
2. **Track ingestion status** in real-time
3. **Query the knowledge base** using natural language
4. **Receive grounded answers** with source attribution

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      User/Client                         │
└───────────────┬─────────────────────────────────────────┘
                │
                ▼
┌───────────────────────────────────────────────────────────┐
│                    FastAPI Server                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │ POST /ingest │  │ GET /status  │  │ POST /query  │   │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘   │
└─────────┼──────────────────┼──────────────────┼───────────┘
          │                  │                  │
          ▼                  ▼                  ▼
    ┌─────────┐        ┌──────────┐      ┌─────────────┐
    │  Redis  │        │ SQLite   │      │  ChromaDB   │
    │  Queue  │        │ Metadata │      │   Vector    │
    └────┬────┘        │   Store  │      │    Store    │
         │             └──────────┘      └──────┬──────┘
         │                                       │
         ▼                                       │
    ┌──────────┐                                │
    │RQ Worker │                                 │
    └────┬─────┘                                │
         │                                       │
         ▼                                       │
    ┌─────────────┐         ┌─────────────────┐│
    │Web Scraper  │────────▶│  Embedding +    ││
    │(BeautifulSoup)        │  Store Chunks   ││
    └─────────────┘         └─────────────────┘│
                                                 │
                                                 ▼
                                        ┌──────────────┐
                                        │ Gemini API   │
                                        │ (Answer Gen) │
                                        └──────────────┘
```

### System Flow

**Ingestion Pipeline:**
1. User submits URL via `POST /ingest-url`
2. API validates URL and creates database record
3. Job is queued in Redis
4. Worker fetches, cleans, and chunks content
5. Embeddings are generated and stored in ChromaDB
6. Status is updated to "completed"

**Query Pipeline:**
1. User submits question via `POST /query`
2. Question is embedded using sentence-transformers
3. ChromaDB performs semantic search
4. Top-k relevant chunks are retrieved
5. Google Gemini generates grounded answer
6. Answer + sources are returned to user

## 🛠️ Technology Stack

| Component | Technology | Why? |
|-----------|-----------|------|
| **API Framework** | FastAPI | Modern async Python framework with automatic docs |
| **Queue** | Redis + RQ | Simple, reliable job queue with Python integration |
| **Metadata DB** | SQLite | Zero-config, perfect for demos (would use PostgreSQL in prod) |
| **Vector DB** | ChromaDB | Lightweight embedded database, no separate server needed |
| **Embeddings** | sentence-transformers | Local processing, no API costs, good quality |
| **LLM** | Google Gemini Pro | FREE tier, reliable answer generation with grounding |
| **Web Scraping** | BeautifulSoup | Robust HTML parsing and content extraction |

## 💡 Design Decisions & Tradeoffs

### Why SQLite?
**Decision:** Use SQLite for metadata storage
**Reasoning:** Zero configuration, perfect for demos and development
**Tradeoff:** Limited concurrent writes
**Production Alternative:** PostgreSQL for better concurrent write handling, ACID compliance at scale, and robust indexing

### Why ChromaDB?
**Decision:** Embedded ChromaDB for vector storage
**Reasoning:** No separate server required, easy setup, good for demos
**Tradeoff:** Limited scalability and distributed deployment options
**Production Alternative:** Qdrant, Pinecone, or Weaviate for horizontal scaling

### Why sentence-transformers?
**Decision:** Use local embeddings (all-MiniLM-L6-v2)
**Reasoning:** No API costs, fast processing, decent quality
**Tradeoff:** Slightly lower quality than OpenAI embeddings
**Production Alternative:** OpenAI text-embedding-ada-002 for better semantic understanding

### Chunking Strategy
**Decision:** Word-based chunking with 50-word overlap
**Reasoning:** Simple, effective, preserves context across boundaries
**Tradeoff:** Doesn't respect sentence/paragraph boundaries
**Future Enhancement:** Semantic chunking or sentence-aware splitting using spaCy/NLTK

## 📊 Database Schemas

### Metadata Database (SQLite)

**Table: `url_ingestions`**
```sql
CREATE TABLE url_ingestions (
    id INTEGER PRIMARY KEY,
    url VARCHAR UNIQUE NOT NULL,
    status ENUM('pending', 'processing', 'completed', 'failed'),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    error_message TEXT,
    chunk_count INTEGER DEFAULT 0,
    title VARCHAR
);
```

### Vector Database (ChromaDB)

**Collection: `web_content`**
- **Documents:** Text chunks (500 words with 50-word overlap)
- **Embeddings:** 384-dimensional vectors (all-MiniLM-L6-v2)
- **Metadata:** url, title, chunk_index, ingestion_id
- **Similarity:** Cosine similarity

## 🚀 Setup & Installation

### Prerequisites
- Python 3.8+
- Redis server
- Google Gemini API key (FREE - get at https://makersuite.google.com/app/apikey)

### Step 1: Clone and Setup

```bash
# Navigate to project directory
cd rag_engine

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env and add your Gemini API key
# GEMINI_API_KEY=AIza...
```

### Step 3: Start Redis

```bash
# Option 1: Using Docker (recommended)
docker run -d -p 6379:6379 redis:7-alpine

# Option 2: Local Redis
redis-server
```

### Step 4: Start the Services

**Terminal 1: Start API Server**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2: Start Background Worker**
```bash
rq worker default --with-scheduler
```

The API will be available at: http://localhost:8000

## 📖 API Documentation

### 1. Root Endpoint
```bash
GET /
```
Returns API information and available endpoints.

**Response:**
```json
{
  "message": "Web-Aware RAG Engine API",
  "version": "1.0.0",
  "endpoints": {
    "POST /ingest-url": "Submit a URL for processing",
    "GET /status/{job_id}": "Check ingestion status",
    "POST /query": "Query the knowledge base"
  }
}
```

### 2. Ingest URL
```bash
POST /ingest-url
Content-Type: application/json

{
  "url": "https://example.com/article"
}
```

**Response (202 Accepted):**
```json
{
  "job_id": 1,
  "status": "accepted",
  "message": "URL queued for processing. Use job_id 1 to check status."
}
```

**cURL Example:**
```bash
curl -X POST "http://localhost:8000/ingest-url" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://en.wikipedia.org/wiki/Artificial_intelligence"}'
```

### 3. Check Status
```bash
GET /status/{job_id}
```

**Response:**
```json
{
  "job_id": 1,
  "url": "https://example.com/article",
  "status": "completed",
  "created_at": "2024-01-15T10:30:00",
  "updated_at": "2024-01-15T10:31:00",
  "chunk_count": 45,
  "error_message": null
}
```

**cURL Example:**
```bash
curl "http://localhost:8000/status/1"
```

### 4. Query Knowledge Base
```bash
POST /query
Content-Type: application/json

{
  "question": "What is artificial intelligence?",
  "top_k": 5
}
```

**Response:**
```json
{
  "answer": "Artificial intelligence (AI) is the simulation of human intelligence processes by machines...",
  "sources": [
    {
      "chunk": "Artificial intelligence (AI) is intelligence demonstrated by machines...",
      "url": "https://en.wikipedia.org/wiki/Artificial_intelligence",
      "title": "Artificial intelligence - Wikipedia"
    }
  ],
  "confidence": "high"
}
```

**cURL Example:**
```bash
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is artificial intelligence?", "top_k": 5}'
```

## 🧪 Usage Example

### Complete Workflow

```bash
# 1. Ingest a URL
curl -X POST "http://localhost:8000/ingest-url" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://en.wikipedia.org/wiki/Machine_learning"}'

# Response: {"job_id": 1, "status": "accepted", ...}

# 2. Check status (wait a few seconds)
curl "http://localhost:8000/status/1"

# Response: {"status": "completed", "chunk_count": 38, ...}

# 3. Query the knowledge base
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is machine learning?"}'

# Response: {"answer": "Machine learning is...", "sources": [...]}
```

### Multiple URLs

```bash
# Ingest multiple related URLs
curl -X POST "http://localhost:8000/ingest-url" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://en.wikipedia.org/wiki/Neural_network"}'

curl -X POST "http://localhost:8000/ingest-url" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://en.wikipedia.org/wiki/Deep_learning"}'

# Query across all ingested content
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"question": "How do neural networks enable deep learning?"}'
```

## 🔒 Security Considerations

### URL Validation
- Only `http://` and `https://` schemes allowed
- Blocks localhost and private IP ranges (192.168.x.x, 10.x.x.x, 127.0.0.1)
- Prevents SSRF (Server-Side Request Forgery) attacks

### Production Security Enhancements
- Add authentication (JWT, OAuth2)
- Implement rate limiting
- Add request size limits
- Validate and sanitize all inputs
- Use HTTPS only
- Add CORS policies

## 🚧 Future Enhancements

### Short Term
- [ ] Add authentication and authorization
- [ ] Implement query caching for frequently asked questions
- [ ] Add support for PDFs and document files
- [ ] Implement rate limiting per user/IP
- [ ] Add API usage metrics and monitoring

### Medium Term
- [ ] Semantic chunking using spaCy or LangChain
- [ ] Query expansion and rewriting
- [ ] Relevance scoring and reranking
- [ ] Support for multiple LLM providers
- [ ] Batch URL ingestion

### Long Term
- [ ] Multi-language support
- [ ] Distributed vector search
- [ ] Real-time updates (webhook support)
- [ ] Graph-based retrieval
- [ ] Fine-tuned embedding models

## 🐛 Troubleshooting

### Redis Connection Error
```
redis.exceptions.ConnectionError: Error connecting to Redis
```
**Solution:** Ensure Redis is running on localhost:6379 or update `REDIS_HOST` and `REDIS_PORT` in `.env`

### Gemini API Error
```
google.api_core.exceptions.PermissionDenied: API key not valid
```
**Solution:** Check that `GEMINI_API_KEY` in `.env` is valid and active. Get a free key at https://makersuite.google.com/app/apikey

### Worker Not Processing Jobs
**Solution:** Ensure the RQ worker is running with correct queue name:
```bash
rq worker default --with-scheduler
```

### ChromaDB Initialization Error
**Solution:** Delete the `chroma_db/` directory and restart:
```bash
rm -rf chroma_db/
```

## 📝 Project Structure

```
rag_engine/
├── app/
│   ├── __init__.py          # Package initialization
│   ├── main.py              # FastAPI application
│   ├── schemas.py           # Pydantic request/response models
│   ├── models.py            # SQLAlchemy database models
│   ├── database.py          # Database connection
│   ├── vector_store.py      # ChromaDB integration
│   ├── worker.py            # Background job processor
│   └── utils.py             # Helper functions
├── config/
│   ├── __init__.py
│   └── settings.py          # Configuration management
├── requirements.txt         # Python dependencies
├── .env.example            # Environment template
├── .gitignore              # Git ignore rules
└── README.md               # This file
```

## 🤝 Contributing

This is a demonstration project. For production use, consider:
- Adding comprehensive tests (pytest)
- Implementing CI/CD pipeline
- Adding Docker/Kubernetes deployment
- Setting up monitoring and logging (Prometheus, Grafana)
- Implementing data backup and recovery

## 📄 License

This project is for educational and demonstration purposes.

## 👨‍💻 Author

Built as a technical assessment demonstrating:
- Modern Python API development
- Asynchronous task processing
- Vector database integration
- RAG system architecture
- Production-ready design thinking

---

**Tech Stack:** FastAPI • Redis • RQ • ChromaDB • SQLite • sentence-transformers • Google Gemini • BeautifulSoup

**Time to Build:** ~4-6 hours

**Star this repo if you found it helpful!** ⭐
