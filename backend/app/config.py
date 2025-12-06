"""Application configuration settings."""

import os
from typing import List
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # OpenAI Configuration
    openai_api_key: str = ""
    
    # Pinecone Configuration
    pinecone_api_key: str = ""
    pinecone_index_name: str = "file-search-index"
    pinecone_verify_ssl: bool = True
    
    # Azure Storage Configuration
    azure_storage_connection_string: str = ""
    azure_storage_container_name: str = "file-uploads"
    save_uploaded_files: bool = True  # Set to False to process files without permanently storing them
    
    # MongoDB Configuration
    mongodb_connection_string: str = ""
    mongodb_database_name: str = "file-search-db"
    mongodb_collection_name: str = "files"
    
    # Application Settings
    upload_dir: str = "./uploads"  # Fallback for local development
    max_file_size_mb: int = 50
    allowed_extensions: str = ".pdf,.txt,.docx,.doc,.xlsx,.xls,.csv,.md"
    
    # Model Settings
    embedding_model: str = "text-embedding-3-small"
    llm_model: str = "gpt-4o-mini"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    
    # Vector Store Performance Settings
    upsert_batch_size: int = 200  # Number of vectors per batch (100-500)
    max_concurrent_batches: int = 3  # Parallel batch uploads (2-5)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
    
    @property
    def allowed_extensions_list(self) -> List[str]:
        """Return list of allowed file extensions."""
        return [ext.strip().lower() for ext in self.allowed_extensions.split(",")]
    
    @property
    def max_file_size_bytes(self) -> int:
        """Return maximum file size in bytes."""
        return self.max_file_size_mb * 1024 * 1024


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

