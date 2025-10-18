"""
Simple test script to demonstrate the RAG engine.
Run this after starting the API and worker.
"""
import requests
import time
import json

BASE_URL = "http://localhost:8000"


def print_json(data):
    """Pretty print JSON response."""
    print(json.dumps(data, indent=2))


def test_root():
    """Test root endpoint."""
    print("\n" + "="*60)
    print("1. Testing Root Endpoint")
    print("="*60)
    response = requests.get(f"{BASE_URL}/")
    print_json(response.json())


def test_ingest(url):
    """Test URL ingestion."""
    print("\n" + "="*60)
    print(f"2. Ingesting URL: {url}")
    print("="*60)
    response = requests.post(
        f"{BASE_URL}/ingest-url",
        json={"url": url}
    )
    data = response.json()
    print_json(data)
    return data["job_id"]


def test_status(job_id, wait_for_completion=True):
    """Test status endpoint."""
    print("\n" + "="*60)
    print(f"3. Checking Status for job_id: {job_id}")
    print("="*60)

    while True:
        response = requests.get(f"{BASE_URL}/status/{job_id}")
        data = response.json()
        print_json(data)

        if not wait_for_completion or data["status"] == "completed":
            return data
        elif data["status"] == "failed":
            print(f"\n❌ Job failed: {data.get('error_message')}")
            return data

        print("\n⏳ Still processing... waiting 3 seconds...")
        time.sleep(3)


def test_query(question, top_k=5):
    """Test query endpoint."""
    print("\n" + "="*60)
    print(f"4. Querying: {question}")
    print("="*60)
    response = requests.post(
        f"{BASE_URL}/query",
        json={"question": question, "top_k": top_k}
    )
    data = response.json()

    print(f"\n📝 Answer:")
    print(data["answer"])
    print(f"\n📚 Sources ({len(data['sources'])} found):")
    for i, source in enumerate(data["sources"], 1):
        print(f"\n  {i}. {source['title']}")
        print(f"     URL: {source['url']}")
        print(f"     Snippet: {source['chunk'][:150]}...")


def main():
    """Run complete test workflow."""
    print("\n" + "🚀"*30)
    print("RAG Engine Test Suite")
    print("🚀"*30)

    try:
        # Test 1: Root endpoint
        test_root()

        # Test 2: Ingest URL
        test_url = "https://en.wikipedia.org/wiki/Artificial_intelligence"
        job_id = test_ingest(test_url)

        # Test 3: Check status (wait for completion)
        test_status(job_id, wait_for_completion=True)

        # Test 4: Query the knowledge base
        test_query("What is artificial intelligence?")

        print("\n" + "✅"*30)
        print("All tests passed!")
        print("✅"*30 + "\n")

    except requests.exceptions.ConnectionError:
        print("\n❌ Error: Could not connect to API.")
        print("Make sure the API server is running: uvicorn app.main:app --reload")
    except Exception as e:
        print(f"\n❌ Error: {e}")


if __name__ == "__main__":
    main()
