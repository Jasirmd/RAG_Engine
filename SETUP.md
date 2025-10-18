# Quick Setup Guide

## Before You Start

1. **Get an OpenAI API Key**: Sign up at https://platform.openai.com/
2. **Install Redis**: Either via Docker or locally
3. **Python 3.8+**: Ensure you have Python installed

## Setup Steps

### 1. Install Dependencies

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install all dependencies
pip install -r requirements.txt
```

This will install:
- FastAPI (web framework)
- uvicorn (ASGI server)
- Redis & RQ (job queue)
- ChromaDB (vector database)
- sentence-transformers (embeddings)
- OpenAI (LLM)
- BeautifulSoup4 (web scraping)
- SQLAlchemy (database ORM)

### 2. Configure Environment

```bash
# Create .env file from template
cp .env.example .env

# Edit .env and add your OpenAI API key
nano .env  # or use any text editor
```

Your `.env` should look like:
```
OPENAI_API_KEY=sk-your-actual-api-key-here
REDIS_HOST=localhost
REDIS_PORT=6379
DATABASE_URL=sqlite:///./rag_engine.db
VECTOR_DB_PATH=./chroma_db
```

### 3. Start Redis

**Option A: Docker (Easiest)**
```bash
docker run -d -p 6379:6379 redis:7-alpine
```

**Option B: Local Installation**
```bash
# macOS
brew install redis
redis-server

# Ubuntu/Debian
sudo apt-get install redis-server
sudo systemctl start redis

# Windows
# Download from https://redis.io/download or use WSL
```

Verify Redis is running:
```bash
redis-cli ping
# Should return: PONG
```

### 4. Start the Application

Open **TWO terminal windows** (both with venv activated):

**Terminal 1: API Server**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete.
✅ Database initialized
```

**Terminal 2: Background Worker**
```bash
rq worker default --with-scheduler
```

You should see:
```
Worker rq:worker:... started
Listening on default...
```

### 5. Test the System

Open a **third terminal** and test the endpoints:

```bash
# Test root endpoint
curl http://localhost:8000/

# Ingest a URL
curl -X POST "http://localhost:8000/ingest-url" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://en.wikipedia.org/wiki/Artificial_intelligence"}'

# Check status (use job_id from previous response)
curl "http://localhost:8000/status/1"

# Wait for status to be "completed", then query
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is artificial intelligence?", "top_k": 5}'
```

## Viewing API Documentation

FastAPI provides automatic interactive documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

You can test all endpoints directly from the browser!

## Troubleshooting

### "Connection refused" when starting API
- **Issue**: Redis not running
- **Solution**: Start Redis first (see step 3)

### "Invalid API key" error
- **Issue**: OpenAI API key not set or invalid
- **Solution**: Check `.env` file has correct `OPENAI_API_KEY`

### Worker not processing jobs
- **Issue**: Worker not started or wrong queue
- **Solution**: Ensure `rq worker default` is running

### "No module named 'app'"
- **Issue**: Running from wrong directory
- **Solution**: Run commands from the `rag_engine` directory

### Port 8000 already in use
- **Solution**: Use a different port:
  ```bash
  uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
  ```

## Next Steps

1. **Read the README.md** for detailed architecture and design decisions
2. **Test with different URLs** to build your knowledge base
3. **Experiment with queries** to see RAG in action
4. **Review the code** in the `app/` directory to understand implementation

## Development Tips

### Hot Reload
Both the API server and worker support hot reload:
- API: Automatically reloads on code changes (due to `--reload` flag)
- Worker: Restart manually or use `watchdog` for auto-reload

### Debugging
Add logging to any file:
```python
import logging
logger = logging.getLogger(__name__)
logger.info("Debug message here")
```

### Clean Start
To reset everything:
```bash
# Stop all processes (Ctrl+C in all terminals)
rm -rf chroma_db/ rag_engine.db
# Restart API and worker
```

## Production Deployment

For production use, you'd need:
- PostgreSQL instead of SQLite
- Hosted Redis (e.g., Redis Cloud, ElastiCache)
- Proper secret management (not .env files)
- Load balancer and multiple workers
- Monitoring (Prometheus + Grafana)
- Logging aggregation (ELK stack)
- Container orchestration (Kubernetes)

See README.md for detailed production considerations.

---

**Ready to build something amazing!** 🚀

If you encounter any issues, check:
1. All dependencies are installed (`pip list`)
2. Redis is running (`redis-cli ping`)
3. .env file has valid OpenAI API key
4. Both API and worker terminals are active
