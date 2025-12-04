"""Pydantic models for API requests and responses."""

from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class FileMetadata(BaseModel):
    """File metadata model."""
    id: str
    filename: str
    original_filename: str
    file_size: int
    file_type: str
    upload_date: datetime
    chunk_count: int = 0


class FileUploadResponse(BaseModel):
    """Response model for file upload."""
    success: bool
    message: str
    file: Optional[FileMetadata] = None


class FileDeleteResponse(BaseModel):
    """Response model for file deletion."""
    success: bool
    message: str
    deleted_file_id: Optional[str] = None


class FileListResponse(BaseModel):
    """Response model for listing files."""
    success: bool
    files: List[FileMetadata]
    total_count: int


class Citation(BaseModel):
    """Citation model for search results."""
    file_id: str
    filename: str
    page_number: Optional[int] = None
    chunk_index: int
    relevance_score: float


class SourceReference(BaseModel):
    """Source reference with actual text from the document."""
    citation: Citation
    source_text: str
    context_before: Optional[str] = None
    context_after: Optional[str] = None


class SearchRequest(BaseModel):
    """Request model for search."""
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    file_ids: Optional[List[str]] = None  # Filter by specific files


class SearchResponse(BaseModel):
    """Response model for search."""
    success: bool
    query: str
    natural_language_response: str
    sources: List[SourceReference]
    total_sources_found: int


class HealthResponse(BaseModel):
    """Response model for health check."""
    status: str
    version: str
    pinecone_connected: bool
    openai_connected: bool

