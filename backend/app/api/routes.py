"""API routes for file management and search."""

import os
from typing import List, Optional
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query
from fastapi.responses import FileResponse

from app.config import get_settings, Settings
from app.models import (
    FileUploadResponse,
    FileDeleteResponse,
    FileListResponse,
    SearchRequest,
    SearchResponse,
    HealthResponse,
)
from app.services import DocumentProcessor, VectorStoreService, SearchService, FileManager


router = APIRouter()

# Initialize services (lazy loading)
_file_manager: Optional[FileManager] = None
_document_processor: Optional[DocumentProcessor] = None
_vector_store: Optional[VectorStoreService] = None
_search_service: Optional[SearchService] = None


def get_file_manager(settings: Settings = Depends(get_settings)) -> FileManager:
    """Get file manager instance."""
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
    file_manager: FileManager = Depends(get_file_manager),
    document_processor: DocumentProcessor = Depends(get_document_processor),
    vector_store: VectorStoreService = Depends(get_vector_store)
):
    """Upload a file and index it for search."""
    # Validate file extension
    extension = Path(file.filename).suffix.lower()
    if extension not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{extension}' not allowed. Allowed types: {settings.allowed_extensions}"
        )
    
    # Read file content
    content = await file.read()
    
    # Validate file size
    if len(content) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.max_file_size_mb}MB"
        )
    
    try:
        # Generate file ID and save file
        file_id = file_manager.generate_file_id()
        file_metadata = await file_manager.save_file(file_id, file.filename, content)
        
        # Get file path for processing
        file_path = file_manager.get_file_content_path(file_id)
        
        # Process document and create chunks
        documents = document_processor.process_file(
            str(file_path),
            file_id,
            file.filename
        )
        
        # Index documents in vector store
        chunk_count = await vector_store.add_documents(documents)
        
        # Update chunk count in metadata
        file_manager.update_chunk_count(file_id, chunk_count)
        file_metadata.chunk_count = chunk_count
        
        return FileUploadResponse(
            success=True,
            message=f"File uploaded and indexed successfully with {chunk_count} chunks",
            file=file_metadata
        )
    
    except Exception as e:
        # Clean up on failure
        if 'file_id' in locals():
            await file_manager.delete_file(file_id)
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/files/{file_id}", response_model=FileDeleteResponse)
async def delete_file(
    file_id: str,
    file_manager: FileManager = Depends(get_file_manager),
    vector_store: VectorStoreService = Depends(get_vector_store)
):
    """Delete a file and remove it from the index."""
    if not file_manager.file_exists(file_id):
        raise HTTPException(status_code=404, detail="File not found")
    
    try:
        # Remove from vector store
        await vector_store.delete_file_vectors(file_id)
        
        # Delete file and metadata
        deleted = await file_manager.delete_file(file_id)
        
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
    file_manager: FileManager = Depends(get_file_manager)
):
    """List all uploaded files."""
    files = file_manager.get_all_files()
    return FileListResponse(
        success=True,
        files=files,
        total_count=len(files)
    )


@router.get("/files/{file_id}/download")
async def download_file(
    file_id: str,
    file_manager: FileManager = Depends(get_file_manager)
):
    """Download a file."""
    file_metadata = file_manager.get_file_metadata(file_id)
    if not file_metadata:
        raise HTTPException(status_code=404, detail="File not found")
    
    file_path = file_manager.get_file_content_path(file_id)
    if not file_path or not file_path.exists():
        raise HTTPException(status_code=404, detail="File content not found")
    
    return FileResponse(
        path=str(file_path),
        filename=file_metadata.original_filename,
        media_type="application/octet-stream"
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

