"""Vector store service using Pinecone for document storage and retrieval."""

import os
import logging
from typing import List, Dict, Any, Optional
import hashlib
import time
import ssl
import certifi
import urllib3
import asyncio
from concurrent.futures import ThreadPoolExecutor

from pinecone import Pinecone, ServerlessSpec
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


class VectorStoreService:
    """Service for managing vector storage with Pinecone."""
    
    def __init__(
        self, 
        pinecone_api_key: str,
        openai_api_key: str,
        index_name: str,
        embedding_model: str = "text-embedding-3-small",
        verify_ssl: bool = True,
        upsert_batch_size: int = 200,
        max_concurrent_batches: int = 3
    ):
        """Initialize vector store service."""
        self.index_name = index_name
        self.upsert_batch_size = upsert_batch_size
        self.max_concurrent_batches = max_concurrent_batches
        
        # Configure SSL based on environment
        if verify_ssl:
            # Try to use certifi CA bundle
            try:
                os.environ['SSL_CERT_FILE'] = certifi.where()
                os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
                print(f"Using certifi CA bundle from: {certifi.where()}")
            except Exception as e:
                print(f"Warning: Could not set certifi CA bundle: {e}")
        else:
            # Disable SSL warnings when verification is disabled
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            print("Warning: SSL verification is disabled. This is not recommended for production.")
        
        # Initialize Pinecone with SSL configuration
        try:
            if verify_ssl:
                self.pc = Pinecone(api_key=pinecone_api_key)
            else:
                # Create Pinecone client without SSL verification
                self.pc = Pinecone(
                    api_key=pinecone_api_key,
                    ssl_verify=False
                )
        except Exception as e:
            print(f"Error initializing Pinecone: {e}")
            raise
        
        # Initialize embeddings
        self.embeddings = OpenAIEmbeddings(
            model=embedding_model,
            openai_api_key=openai_api_key
        )
        
        # Create or connect to index
        self._ensure_index_exists()
        self.index = self.pc.Index(index_name)
    
    def _ensure_index_exists(self):
        """Create Pinecone index if it doesn't exist."""
        existing_indexes = [idx.name for idx in self.pc.list_indexes()]
        
        if self.index_name not in existing_indexes:
            self.pc.create_index(
                name=self.index_name,
                dimension=1536,  # Dimension for text-embedding-3-small
                metric="cosine",
                spec=ServerlessSpec(
                    cloud="aws",
                    region="us-east-1"
                )
            )
            # Wait for index to be ready
            time.sleep(5)
    
    def _generate_vector_id(self, file_id: str, chunk_index: int) -> str:
        """Generate unique vector ID."""
        return f"{file_id}_{chunk_index}"
    
    async def add_documents(self, documents: List[Document]) -> int:
        """Add documents to the vector store."""
        if not documents:
            return 0
        
        add_docs_start = time.time()
        logger.info(f"Starting to add {len(documents)} documents to vector store")
        
        # Generate embeddings in batches to avoid rate limits and memory issues
        embedding_start = time.time()
        texts = [doc.page_content for doc in documents]
        total_chars = sum(len(text) for text in texts)
        logger.info(f"Generating embeddings for {len(texts)} chunks ({total_chars} total characters)")
        
        # Process embeddings in batches
        embedding_batch_size = 500  # OpenAI can handle larger batches
        embeddings = []
        
        for i in range(0, len(texts), embedding_batch_size):
            batch_texts = texts[i:i + embedding_batch_size]
            batch_embeddings = self.embeddings.embed_documents(batch_texts)
            embeddings.extend(batch_embeddings)
            
            if len(texts) > embedding_batch_size:
                logger.info(f"Embedded {min(i + embedding_batch_size, len(texts))}/{len(texts)} chunks")
        
        embedding_duration = time.time() - embedding_start
        if embedding_duration > 0:
            chunks_per_sec = len(texts)/embedding_duration
            logger.info(f"Embeddings generated in {embedding_duration:.2f}s ({chunks_per_sec:.2f} chunks/s)")
        else:
            logger.info(f"Embeddings generated in <1s")
        
        # Prepare vectors for upsert
        prepare_start = time.time()
        vectors = []
        for doc, embedding in zip(documents, embeddings):
            vector_id = self._generate_vector_id(
                doc.metadata["file_id"],
                doc.metadata["chunk_index"]
            )
            
            # Build metadata - only include page_number if it's not None
            metadata = {
                "file_id": doc.metadata["file_id"],
                "filename": doc.metadata["filename"],
                "chunk_index": doc.metadata["chunk_index"],
                "total_chunks": doc.metadata["total_chunks"],
                "text": doc.page_content[:3500]  # Pinecone metadata limit
            }
            
            # Add page_number only if it exists (for PDFs)
            if doc.metadata.get("page_number") is not None:
                metadata["page_number"] = doc.metadata["page_number"]
            
            vectors.append({
                "id": vector_id,
                "values": embedding,
                "metadata": metadata
            })
        
        prepare_duration = time.time() - prepare_start
        logger.info(f"Vectors prepared in {prepare_duration*1000:.2f}ms")
        
        # Upsert in batches with parallel processing
        upsert_start = time.time()
        batch_size = self.upsert_batch_size
        total_batches = (len(vectors) + batch_size - 1) // batch_size
        logger.info(f"Upserting {len(vectors)} vectors in {total_batches} batches of {batch_size}")
        
        # Prepare batches
        batches = [vectors[i:i + batch_size] for i in range(0, len(vectors), batch_size)]
        upserted_count = 0
        
        async def upsert_batch_async(batch_num: int, batch: List[Dict]) -> tuple[int, float]:
            """Upsert a batch asynchronously."""
            batch_start = time.time()
            loop = asyncio.get_event_loop()
            
            # Run the synchronous upsert in a thread pool
            await loop.run_in_executor(None, lambda: self.index.upsert(vectors=batch))
            
            batch_duration = time.time() - batch_start
            return batch_num, batch_duration
        
        async def upsert_all_batches():
            """Upsert all batches with concurrency control."""
            semaphore = asyncio.Semaphore(self.max_concurrent_batches)
            
            async def upsert_with_semaphore(batch_num: int, batch: List[Dict]):
                async with semaphore:
                    return await upsert_batch_async(batch_num, batch)
            
            tasks = [
                upsert_with_semaphore(i + 1, batch) 
                for i, batch in enumerate(batches)
            ]
            
            # Process with progress logging
            for coro in asyncio.as_completed(tasks):
                batch_num, batch_duration = await coro
                logger.info(f"Batch {batch_num}/{total_batches} upserted in {batch_duration*1000:.2f}ms")
        
        # Run async upserts
        await upsert_all_batches()
        
        upsert_duration = time.time() - upsert_start
        total_duration = time.time() - add_docs_start
        vectors_per_sec = len(vectors) / upsert_duration if upsert_duration > 0 else 0
        
        logger.info(f"Total vector upsert time: {upsert_duration:.2f}s ({vectors_per_sec:.1f} vectors/s)")
        logger.info(f"Total add_documents time: {total_duration:.2f}s (Embedding={embedding_duration:.2f}s, Prepare={prepare_duration:.2f}s, Upsert={upsert_duration:.2f}s)")
        
        return len(vectors)
    
    async def delete_file_vectors(self, file_id: str) -> int:
        """Delete all vectors associated with a file."""
        # Query to get all vector IDs for this file
        # We'll use a filter and delete by ID prefix
        try:
            # Delete by filter
            self.index.delete(filter={"file_id": {"$eq": file_id}})
            return 1
        except Exception as e:
            print(f"Error deleting vectors: {e}")
            return 0
    
    async def search(
        self, 
        query: str, 
        top_k: int = 5,
        file_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Search for similar documents."""
        # Generate query embedding
        query_embedding = self.embeddings.embed_query(query)
        
        # Build filter if file_ids specified
        filter_dict = None
        if file_ids:
            filter_dict = {"file_id": {"$in": file_ids}}
        
        # Query Pinecone
        results = self.index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True,
            filter=filter_dict
        )
        
        # Format results
        search_results = []
        for match in results.matches:
            search_results.append({
                "score": match.score,
                "file_id": match.metadata.get("file_id"),
                "filename": match.metadata.get("filename"),
                "chunk_index": match.metadata.get("chunk_index"),
                "page_number": match.metadata.get("page_number"),
                "text": match.metadata.get("text", "")
            })
        
        return search_results
    
    def get_index_stats(self) -> Dict[str, Any]:
        """Get index statistics."""
        return self.index.describe_index_stats()

