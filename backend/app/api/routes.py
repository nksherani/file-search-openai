"""API routes for file management and search."""

import os
import time
import logging
from typing import List, Optional
from pathlib import Path
from datetime import datetime

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query
from fastapi.responses import FileResponse, StreamingResponse

from app.config import get_settings, Settings
from app.models import (
    FileMetadata,
    FileUploadResponse,
    FileDeleteResponse,
    FileListResponse,
    SearchRequest,
    SearchResponse,
    HealthResponse,
)
from app.services import (
    DocumentProcessor, 
    VectorStoreService, 
    SearchService, 
    FileManager,
    AzureBlobManager,
    CosmosDBService,
    MongoDBService
)

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


router = APIRouter()

# Initialize services (lazy loading)
_file_manager: Optional[FileManager] = None
_azure_blob_manager: Optional[AzureBlobManager] = None
_cosmos_db_service: Optional[CosmosDBService] = None
_document_processor: Optional[DocumentProcessor] = None
_vector_store: Optional[VectorStoreService] = None
_search_service: Optional[SearchService] = None


def get_azure_blob_manager(settings: Settings = Depends(get_settings)) -> AzureBlobManager:
    """Get Azure Blob Storage manager instance."""
    global _azure_blob_manager
    if _azure_blob_manager is None:
        _azure_blob_manager = AzureBlobManager(
            connection_string=settings.azure_storage_connection_string,
            container_name=settings.azure_storage_container_name
        )
    return _azure_blob_manager


def get_cosmos_db_service(settings: Settings = Depends(get_settings)):
    """Get database service instance (Cosmos DB or MongoDB based on config)."""
    global _cosmos_db_service
    if _cosmos_db_service is None:
        if settings.use_mongodb and settings.mongodb_connection_string:
            # Use MongoDB
            logger.info("Using MongoDB for metadata storage")
            _cosmos_db_service = MongoDBService(
                connection_string=settings.mongodb_connection_string,
                database_name=settings.mongodb_database_name,
                collection_name=settings.mongodb_collection_name
            )
        elif settings.azure_cosmos_endpoint and settings.azure_cosmos_key:
            # Use Cosmos DB
            logger.info("Using Azure Cosmos DB for metadata storage")
            _cosmos_db_service = CosmosDBService(
                endpoint=settings.azure_cosmos_endpoint,
                key=settings.azure_cosmos_key,
                database_name=settings.azure_cosmos_database_name,
                container_name=settings.azure_cosmos_container_name
            )
        else:
            raise ValueError("No database configuration found. Set either MongoDB or Cosmos DB settings.")
    return _cosmos_db_service


def get_file_manager(settings: Settings = Depends(get_settings)) -> FileManager:
    """Get file manager instance (fallback for local development)."""
    global _file_manager
    if _file_manager is None:
        _file_manager = FileManager(settings.upload_dir)
    return _file_manager


def get_document_processor(settings: Settings = Depends(get_settings)) -> DocumentProcessor:
    """Get document processor instance."""
    global _document_processor
    if _document_processor is None:
        _document_processor = DocumentProcessor(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap
        )
    return _document_processor


def get_vector_store(settings: Settings = Depends(get_settings)) -> VectorStoreService:
    """Get vector store instance."""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStoreService(
            pinecone_api_key=settings.pinecone_api_key,
            openai_api_key=settings.openai_api_key,
            index_name=settings.pinecone_index_name,
            embedding_model=settings.embedding_model,
            verify_ssl=settings.pinecone_verify_ssl
        )
    return _vector_store


def get_search_service(settings: Settings = Depends(get_settings)) -> SearchService:
    """Get search service instance."""
    global _search_service
    if _search_service is None:
        _search_service = SearchService(
            openai_api_key=settings.openai_api_key,
            llm_model=settings.llm_model
        )
    return _search_service


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: Settings = Depends(get_settings)):
    """Check API health and service connections."""
    pinecone_connected = False
    openai_connected = False
    
    try:
        if settings.pinecone_api_key:
            from pinecone import Pinecone
            if settings.pinecone_verify_ssl:
                pc = Pinecone(api_key=settings.pinecone_api_key)
            else:
                pc = Pinecone(api_key=settings.pinecone_api_key, ssl_verify=False)
            pc.list_indexes()
            pinecone_connected = True
    except Exception:
        pass
    
    try:
        if settings.openai_api_key:
            import openai
            client = openai.OpenAI(api_key=settings.openai_api_key)
            client.models.list()
            openai_connected = True
    except Exception:
        pass
    
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        pinecone_connected=pinecone_connected,
        openai_connected=openai_connected
    )


@router.post("/files/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    blob_manager: AzureBlobManager = Depends(get_azure_blob_manager),
    cosmos_db: CosmosDBService = Depends(get_cosmos_db_service),
    document_processor: DocumentProcessor = Depends(get_document_processor),
    vector_store: VectorStoreService = Depends(get_vector_store)
):
    """Upload a file and index it for search."""
    upload_start_time = time.time()
    logger.info(f"=== Starting file upload: {file.filename} ===")
    
    # Validate file extension
    validation_start = time.time()
    extension = Path(file.filename).suffix.lower()
    if extension not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{extension}' not allowed. Allowed types: {settings.allowed_extensions}"
        )
    logger.info(f"File extension validation completed in {(time.time() - validation_start)*1000:.2f}ms")
    
    # Read file content
    read_start = time.time()
    content = await file.read()
    read_duration = time.time() - read_start
    
    # Avoid division by zero for very fast reads
    if read_duration > 0:
        mb_per_sec = len(content)/(1024*1024)/read_duration
        logger.info(f"File read completed: {len(content)} bytes in {read_duration*1000:.2f}ms ({mb_per_sec:.2f} MB/s)")
    else:
        logger.info(f"File read completed: {len(content)} bytes in <1ms")
    
    # Validate file size
    if len(content) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.max_file_size_mb}MB"
        )
    
    file_id = None
    blob_name = None
    
    try:
        # Generate file ID
        save_start = time.time()
        file_id = blob_manager.generate_file_id()
        logger.info(f"Generated file ID: {file_id}")
        
        # Save file to Azure Blob Storage
        blob_name = await blob_manager.save_file(file_id, file.filename, content)
        save_duration = time.time() - save_start
        logger.info(f"File saved to Azure Blob Storage in {save_duration*1000:.2f}ms")
        
        # Create metadata in Cosmos DB
        metadata_create_start = time.time()
        file_metadata = FileMetadata(
            id=file_id,
            filename=blob_name,
            original_filename=file.filename,
            file_size=len(content),
            file_type=extension,
            upload_date=datetime.utcnow(),
            chunk_count=0
        )
        file_metadata = await cosmos_db.create_file_metadata(file_metadata)
        metadata_create_duration = time.time() - metadata_create_start
        logger.info(f"Metadata created in Cosmos DB in {metadata_create_duration*1000:.2f}ms")
        
        # Download file for processing (temporary)
        process_start = time.time()
        file_stream = await blob_manager.get_file_stream(file_id, file.filename)
        
        # Save temporarily for processing
        temp_path = Path(settings.upload_dir) / blob_name
        temp_path.parent.mkdir(parents=True, exist_ok=True)
        with open(temp_path, 'wb') as f:
            f.write(file_stream.getvalue())
        
        # Process document and create chunks
        documents = document_processor.process_file(
            str(temp_path),
            file_id,
            file.filename
        )
        
        # Clean up temporary file
        temp_path.unlink()
        
        process_duration = time.time() - process_start
        logger.info(f"Document processing completed: {len(documents)} chunks created in {process_duration:.2f}s")
        
        # Index documents in vector store
        index_start = time.time()
        chunk_count = await vector_store.add_documents(documents)
        index_duration = time.time() - index_start
        logger.info(f"Vector indexing completed: {chunk_count} chunks indexed in {index_duration:.2f}s")
        
        # Update chunk count in Cosmos DB
        metadata_update_start = time.time()
        await cosmos_db.update_chunk_count(file_id, chunk_count)
        file_metadata.chunk_count = chunk_count
        metadata_update_duration = time.time() - metadata_update_start
        logger.info(f"Metadata updated in Cosmos DB in {metadata_update_duration*1000:.2f}ms")
        
        total_duration = time.time() - upload_start_time
        logger.info(f"=== File upload completed successfully in {total_duration:.2f}s ===")
        logger.info(f"Breakdown: Read={read_duration*1000:.0f}ms, Save={save_duration*1000:.0f}ms, Process={process_duration*1000:.0f}ms, Index={index_duration*1000:.0f}ms, Metadata={metadata_create_duration+metadata_update_duration:.0f}ms")
        
        return FileUploadResponse(
            success=True,
            message=f"File uploaded and indexed successfully with {chunk_count} chunks",
            file=file_metadata
        )
    
    except Exception as e:
        logger.error(f"File upload failed after {(time.time() - upload_start_time):.2f}s: {str(e)}", exc_info=True)
        # Clean up on failure
        if file_id and blob_name:
            try:
                await blob_manager.delete_file(file_id, file.filename)
                await cosmos_db.delete_file_metadata(file_id)
            except Exception as cleanup_error:
                logger.error(f"Cleanup failed: {cleanup_error}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/files/{file_id}", response_model=FileDeleteResponse)
async def delete_file(
    file_id: str,
    blob_manager: AzureBlobManager = Depends(get_azure_blob_manager),
    cosmos_db: CosmosDBService = Depends(get_cosmos_db_service),
    vector_store: VectorStoreService = Depends(get_vector_store)
):
    """Delete a file and remove it from the index."""
    # Check if file exists in Cosmos DB
    if not cosmos_db.file_exists(file_id):
        raise HTTPException(status_code=404, detail="File not found")
    
    try:
        # Get file metadata to get filename
        file_metadata = await cosmos_db.get_file_metadata(file_id)
        if not file_metadata:
            raise HTTPException(status_code=404, detail="File not found")
        
        # Remove from vector store
        await vector_store.delete_file_vectors(file_id)
        
        # Delete from Azure Blob Storage
        await blob_manager.delete_file(file_id, file_metadata.original_filename)
        
        # Delete metadata from Cosmos DB
        deleted = await cosmos_db.delete_file_metadata(file_id)
        
        if deleted:
            return FileDeleteResponse(
                success=True,
                message="File deleted successfully",
                deleted_file_id=file_id
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to delete file")
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/files", response_model=FileListResponse)
async def list_files(
    cosmos_db: CosmosDBService = Depends(get_cosmos_db_service)
):
    """List all uploaded files."""
    files = await cosmos_db.get_all_files()
    return FileListResponse(
        success=True,
        files=files,
        total_count=len(files)
    )


@router.get("/files/{file_id}/download")
async def download_file(
    file_id: str,
    blob_manager: AzureBlobManager = Depends(get_azure_blob_manager),
    cosmos_db: CosmosDBService = Depends(get_cosmos_db_service)
):
    """Download a file."""
    # Get file metadata
    metadata = await cosmos_db.get_file_metadata(file_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="File not found")
    
    # Download file from Azure Blob Storage
    file_content = await blob_manager.get_file(file_id, metadata.original_filename)
    if not file_content:
        raise HTTPException(status_code=404, detail="File not found in storage")
    
    # Return as streaming response
    return StreamingResponse(
        iter([file_content]),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{metadata.original_filename}"'
        }
    )


@router.post("/search", response_model=SearchResponse)
async def search_files(
    request: SearchRequest,
    vector_store: VectorStoreService = Depends(get_vector_store),
    search_service: SearchService = Depends(get_search_service)
):
    """Search within uploaded files and get natural language responses."""
    try:
        # Perform vector search
        search_results = await vector_store.search(
            query=request.query,
            top_k=request.top_k,
            file_ids=request.file_ids
        )
        
        # Generate natural language response
        response = await search_service.generate_response(
            query=request.query,
            search_results=search_results
        )
        
        return response
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

