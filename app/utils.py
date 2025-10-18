"""
Utility functions for web scraping, text processing, and LLM integration.
"""
import requests
from bs4 import BeautifulSoup
from typing import List, Dict
from urllib.parse import urlparse


def is_valid_url(url: str) -> bool:
    """
    Basic URL validation to prevent local/internal URLs for security.

    Args:
        url: URL string to validate

    Returns:
        True if URL is valid and safe, False otherwise
    """
    try:
        parsed = urlparse(url)

        # Only allow http/https schemes
        if parsed.scheme not in ['http', 'https']:
            return False

        # Block localhost and common internal IPs
        hostname = parsed.hostname or ''
        if hostname in ['localhost', '127.0.0.1', '0.0.0.0', '::1']:
            return False

        # Block private IP ranges (basic check)
        if hostname.startswith('192.168.') or hostname.startswith('10.') or hostname.startswith('172.'):
            return False

        return True
    except Exception:
        return False


def normalize_url(url: str) -> str:
    """
    Normalize URL by removing trailing slashes and cleaning up.

    Args:
        url: URL to normalize

    Returns:
        Normalized URL string
    """
    url = url.strip()
    # Remove trailing slash for cleaner URLs
    if url.endswith('/') and url.count('/') > 2:  # Don't remove if it's just http://domain/
        url = url.rstrip('/')
    return url


def fetch_web_content(url: str) -> Dict[str, str]:
    """
    Fetch and clean web content from a URL.

    Args:
        url: URL to fetch

    Returns:
        Dict with 'title', 'content', and 'url' keys

    Raises:
        ValueError: If URL is invalid or unsafe
        requests.exceptions.RequestException: If fetching fails
    """
    url = normalize_url(url)

    if not is_valid_url(url):
        raise ValueError(f"Invalid or unsafe URL: {url}")

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, 'html.parser')

    # Remove script, style, and navigation elements
    for element in soup(["script", "style", "nav", "footer", "header", "aside"]):
        element.decompose()

    # Get title
    title = soup.title.string.strip() if soup.title and soup.title.string else "No Title"

    # Get text content
    text = soup.get_text()

    # Clean text: remove extra whitespace and empty lines
    lines = (line.strip() for line in text.splitlines())
    chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
    text = ' '.join(chunk for chunk in chunks if chunk)

    return {
        "title": title,
        "content": text,
        "url": url
    }


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """
    Split text into overlapping chunks for better context preservation.

    This chunking strategy uses word-based splitting with overlap to ensure
    that context is preserved across chunk boundaries. This is important for
    semantic search and retrieval quality.

    Args:
        text: The text to chunk
        chunk_size: Number of words per chunk (default: 500)
        overlap: Number of overlapping words between chunks (default: 50)

    Returns:
        List of text chunks

    Raises:
        ValueError: If overlap >= chunk_size
    """
    if overlap >= chunk_size:
        raise ValueError(f"Overlap ({overlap}) must be less than chunk_size ({chunk_size})")

    words = text.split()
    if not words:
        return []

    chunks = []
    step = chunk_size - overlap

    for i in range(0, len(words), step):
        chunk = ' '.join(words[i:i + chunk_size])
        if chunk:
            chunks.append(chunk)
        # Stop if we've covered all words
        if i + chunk_size >= len(words):
            break

    return chunks


def generate_answer(question: str, search_results: dict) -> str:
    """
    Generate a grounded answer using Google Gemini API based on retrieved context.

    This function takes the search results from the vector database and uses
    them as context for the LLM to generate a factual, grounded answer.

    Args:
        question: User's question
        search_results: Results from vector store search

    Returns:
        Generated answer string

    Raises:
        Exception: If API call fails
    """
    import google.generativeai as genai
    from config.settings import settings
    import logging

    logger = logging.getLogger(__name__)

    # Configure Gemini API
    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.5-flash')

    # Prepare context from search results
    context_parts = []
    for i, (doc, meta) in enumerate(zip(
        search_results['documents'][0],
        search_results['metadatas'][0]
    )):
        source_title = meta.get('title', 'Unknown')
        source_url = meta.get('url', 'Unknown')
        context_parts.append(f"[Source {i+1}: {source_title}]\n{doc}")
        logger.info(f"📄 Chunk {i+1} length: {len(doc)} chars, first 100 chars: {doc[:100]}")

    context = "\n\n---\n\n".join(context_parts)
    logger.info(f"📝 Total context length sent to LLM: {len(context)} characters")

    prompt = f"""You are a helpful AI assistant. Answer the question based on the context provided below.

Context from web sources:
{context}

Question: {question}

Instructions:
- Use the context above to answer the question thoroughly and accurately
- If the exact answer isn't in the context, use related information to provide a helpful response
- Be detailed and comprehensive in your answer
- Cite which sources you're using when relevant

Answer:"""

    # Generate response using Gemini
    response = model.generate_content(
        prompt,
        generation_config={
            'temperature': 0.3,
            'max_output_tokens': 500,
        }
    )

    # Extract text from response parts
    if response.candidates:
        parts = response.candidates[0].content.parts
        return ''.join(part.text for part in parts if hasattr(part, 'text'))
    else:
        return "I couldn't generate an answer based on the provided context."
