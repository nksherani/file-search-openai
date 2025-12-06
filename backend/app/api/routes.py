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
    AzureBlobManager,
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
_azure_blob_manager: Optional[AzureBlobManager] = None
_mongodb_service: Optional[MongoDBService] = None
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


def get_mongodb_service(settings: Settings = Depends(get_settings)) -> MongoDBService:
    """Get MongoDB service instance."""
    global _mongodb_service
    if _mongodb_service is None:
        if not settings.mongodb_connection_string:
            raise ValueError("MongoDB connection string not configured. Set MONGODB_CONNECTION_STRING in .env")
        logger.info("Initializing MongoDB for metadata storage")
        _mongodb_service = MongoDBService(
            connection_string=settings.mongodb_connection_string,
            database_name=settings.mongodb_database_name,
            collection_name=settings.mongodb_collection_name
        )
    return _mongodb_service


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
            verify_ssl=settings.pinecone_verify_ssl,
            upsert_batch_size=settings.upsert_batch_size,
            max_concurrent_batches=settings.max_concurrent_batches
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
    mongodb: MongoDBService = Depends(get_mongodb_service),
    document_processor: DocumentProcessor = Depends(get_document_processor),
    vector_store: VectorStoreService = Depends(get_vector_store)
):
    """Upload a file and index it for search."""
    upload_start_time = time.time()
    logger.info(f"=== Starting file upload: {file.filename} (save_files={settings.save_uploaded_files}) ===")
    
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
    temp_path = None
    
    try:
        # Generate file ID
        save_start = time.time()
        file_id = blob_manager.generate_file_id()
        logger.info(f"Generated file ID: {file_id}")
        
        # Conditionally save file to Azure Blob Storage
        if settings.save_uploaded_files:
            blob_name = await blob_manager.save_file(file_id, file.filename, content)
            save_duration = time.time() - save_start
            logger.info(f"File saved to Azure Blob Storage in {save_duration*1000:.2f}ms")
        else:
            # Generate blob name for metadata consistency
            blob_name = blob_manager._get_blob_name(file_id, file.filename)
            save_duration = 0
            logger.info(f"Skipping Azure Blob Storage (save_uploaded_files=False)")
        
        # Create metadata in database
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
        file_metadata = await mongodb.create_file_metadata(file_metadata)
        metadata_create_duration = time.time() - metadata_create_start
        logger.info(f"Metadata created in database in {metadata_create_duration*1000:.2f}ms")
        
        # Prepare file for processing
        process_start = time.time()
        temp_path = Path(settings.upload_dir) / blob_name
        temp_path.parent.mkdir(parents=True, exist_ok=True)
        
        if settings.save_uploaded_files:
            # Download from Azure Blob for processing
            file_stream = await blob_manager.get_file_stream(file_id, file.filename)
            with open(temp_path, 'wb') as f:
                f.write(file_stream.getvalue())
        else:
            # Save directly from memory for processing
            with open(temp_path, 'wb') as f:
                f.write(content)
        
        # Process document and create chunks
        documents = document_processor.process_file(
            str(temp_path),
            file_id,
            file.filename
        )
        
        # Clean up temporary file
        temp_path.unlink()
        temp_path = None
        
        process_duration = time.time() - process_start
        logger.info(f"Document processing completed: {len(documents)} chunks created in {process_duration:.2f}s")
        
        # Index documents in vector store
        index_start = time.time()
        chunk_count = await vector_store.add_documents(documents)
        index_duration = time.time() - index_start
        logger.info(f"Vector indexing completed: {chunk_count} chunks indexed in {index_duration:.2f}s")
        
        # Update chunk count in database
        metadata_update_start = time.time()
        await mongodb.update_chunk_count(file_id, chunk_count)
        file_metadata.chunk_count = chunk_count
        metadata_update_duration = time.time() - metadata_update_start
        logger.info(f"Metadata updated in database in {metadata_update_duration*1000:.2f}ms")
        
        total_duration = time.time() - upload_start_time
        logger.info(f"=== File upload completed successfully in {total_duration:.2f}s ===")
        logger.info(f"Breakdown: Read={read_duration*1000:.0f}ms, Save={save_duration*1000:.0f}ms, Process={process_duration*1000:.0f}ms, Index={index_duration*1000:.0f}ms, Metadata={metadata_create_duration+metadata_update_duration:.0f}ms")
        
        message = f"File indexed successfully with {chunk_count} chunks"
        if not settings.save_uploaded_files:
            message += " (file not stored - download unavailable)"
        
        return FileUploadResponse(
            success=True,
            message=message,
            file=file_metadata
        )
    
    except Exception as e:
        logger.error(f"File upload failed after {(time.time() - upload_start_time):.2f}s: {str(e)}", exc_info=True)
        # Clean up on failure
        if file_id:
            try:
                if settings.save_uploaded_files and blob_name:
                    await blob_manager.delete_file(file_id, file.filename)
                await mongodb.delete_file_metadata(file_id)
                if temp_path and temp_path.exists():
                    temp_path.unlink()
            except Exception as cleanup_error:
                logger.error(f"Cleanup failed: {cleanup_error}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/files/{file_id}", response_model=FileDeleteResponse)
async def delete_file(
    file_id: str,
    settings: Settings = Depends(get_settings),
    blob_manager: AzureBlobManager = Depends(get_azure_blob_manager),
    mongodb: MongoDBService = Depends(get_mongodb_service),
    vector_store: VectorStoreService = Depends(get_vector_store)
):
    """Delete a file and remove it from the index."""
    # Check if file exists in database
    if not await mongodb.file_exists(file_id):
        raise HTTPException(status_code=404, detail="File not found")
    
    try:
        # Get file metadata to get filename
        file_metadata = await mongodb.get_file_metadata(file_id)
        if not file_metadata:
            raise HTTPException(status_code=404, detail="File not found")
        
        # Remove from vector store
        await vector_store.delete_file_vectors(file_id)
        
        # Delete from Azure Blob Storage (only if files are being saved)
        if settings.save_uploaded_files:
            await blob_manager.delete_file(file_id, file_metadata.original_filename)
        
        # Delete metadata from database
        deleted = await mongodb.delete_file_metadata(file_id)
        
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
    mongodb: MongoDBService = Depends(get_mongodb_service)
):
    """List all uploaded files."""
    files = await mongodb.get_all_files()
    return FileListResponse(
        success=True,
        files=files,
        total_count=len(files)
    )


@router.get("/files/{file_id}/download")
async def download_file(
    file_id: str,
    settings: Settings = Depends(get_settings),
    blob_manager: AzureBlobManager = Depends(get_azure_blob_manager),
    mongodb: MongoDBService = Depends(get_mongodb_service)
):
    """Download a file."""
    # Check if file storage is enabled
    if not settings.save_uploaded_files:
        raise HTTPException(
            status_code=400, 
            detail="File download is not available. Files are not being stored (SAVE_UPLOADED_FILES=False)"
        )
    
    # Get file metadata
    metadata = await mongodb.get_file_metadata(file_id)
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

