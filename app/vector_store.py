"""
Vector database integration using ChromaDB.
Handles document embedding and semantic search.
"""
import chromadb
from sentence_transformers import SentenceTransformer


class VectorStore:
    """
    Vector database wrapper using ChromaDB and sentence-transformers.

    Provides methods to add documents and search for similar content.
    Uses local embeddings (all-MiniLM-L6-v2) to avoid API costs.
    """

    def __init__(self, persist_directory="./chroma_db"):
        """
        Initialize the vector store.

        Args:
            persist_directory: Path where ChromaDB will store data
        """
        # Use PersistentClient for modern ChromaDB API
        self.client = chromadb.PersistentClient(path=persist_directory)

        # Create or get collection for web content
        self.collection = self.client.get_or_create_collection(
            name="web_content",
            metadata={"hnsw:space": "cosine"}  # Use cosine similarity
        )

        # Load embedding model (runs locally, no API calls)
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

    def add_documents(self, texts, metadatas, ids):
        """
        Add documents to the vector store.

        Args:
            texts: List of text chunks to embed and store
            metadatas: List of metadata dicts for each chunk
            ids: List of unique IDs for each chunk
        """
        # Generate embeddings
        embeddings = self.embedding_model.encode(texts).tolist()

        # Store in ChromaDB
        self.collection.add(
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
            ids=ids
        )

    def search(self, query, n_results=5):
        """
        Search for documents similar to the query.

        Args:
            query: Search query string
            n_results: Number of results to return

        Returns:
            Dict containing documents, metadatas, and distances
        """
        # Generate query embedding
        query_embedding = self.embedding_model.encode([query]).tolist()

        # Search in ChromaDB
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=n_results
        )

        return results


def get_vector_store():
    """
    Factory function to create a VectorStore instance.

    Using a factory pattern avoids module-level initialization issues
    and allows proper configuration from settings.

    Returns:
        VectorStore instance
    """
    from config.settings import settings
    return VectorStore(persist_directory=settings.VECTOR_DB_PATH)
