"""File management service for handling uploads, storage, and metadata."""

import os
import uuid
import json
import shutil
from datetime import datetime
from typing import List, Optional, Dict
from pathlib import Path

from app.models import FileMetadata


class FileManager:
    """Service for managing file storage and metadata."""
    
    def __init__(self, upload_dir: str):
        """Initialize file manager."""
        self.upload_dir = Path(upload_dir)
        self.metadata_file = self.upload_dir / "metadata.json"
        self._ensure_upload_dir()
        self._metadata: Dict[str, dict] = self._load_metadata()
    
    def _ensure_upload_dir(self):
        """Create upload directory if it doesn't exist."""
        self.upload_dir.mkdir(parents=True, exist_ok=True)
    
    def _load_metadata(self) -> Dict[str, dict]:
        """Load metadata from file."""
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}
    
    def _save_metadata(self):
        """Save metadata to file."""
        with open(self.metadata_file, "w") as f:
            json.dump(self._metadata, f, indent=2, default=str)
    
    def generate_file_id(self) -> str:
        """Generate unique file ID."""
        return str(uuid.uuid4())
    
    def get_file_path(self, file_id: str, filename: str) -> Path:
        """Get full path for a file."""
        extension = Path(filename).suffix
        return self.upload_dir / f"{file_id}{extension}"
    
    async def save_file(
        self, 
        file_id: str, 
        filename: str, 
        content: bytes
    ) -> FileMetadata:
        """Save uploaded file and create metadata."""
        file_path = self.get_file_path(file_id, filename)
        
        # Save file content
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Create metadata
        metadata = FileMetadata(
            id=file_id,
            filename=file_path.name,
            original_filename=filename,
            file_size=len(content),
            file_type=Path(filename).suffix.lower(),
            upload_date=datetime.utcnow(),
            chunk_count=0
        )
        
        # Store metadata
        self._metadata[file_id] = metadata.model_dump()
        self._save_metadata()
        
        return metadata
    
    def update_chunk_count(self, file_id: str, chunk_count: int):
        """Update the chunk count for a file."""
        if file_id in self._metadata:
            self._metadata[file_id]["chunk_count"] = chunk_count
            self._save_metadata()
    
    async def delete_file(self, file_id: str) -> bool:
        """Delete a file and its metadata."""
        if file_id not in self._metadata:
            return False
        
        # Get file info
        file_info = self._metadata[file_id]
        file_path = self.upload_dir / file_info["filename"]
        
        # Delete physical file
        if file_path.exists():
            os.remove(file_path)
        
        # Remove metadata
        del self._metadata[file_id]
        self._save_metadata()
        
        return True
    
    def get_file_metadata(self, file_id: str) -> Optional[FileMetadata]:
        """Get metadata for a specific file."""
        if file_id in self._metadata:
            data = self._metadata[file_id]
            # Handle datetime conversion
            if isinstance(data.get("upload_date"), str):
                data["upload_date"] = datetime.fromisoformat(data["upload_date"])
            return FileMetadata(**data)
        return None
    
    def get_all_files(self) -> List[FileMetadata]:
        """Get metadata for all files."""
        files = []
        for file_id, data in self._metadata.items():
            try:
                # Handle datetime conversion
                if isinstance(data.get("upload_date"), str):
                    data["upload_date"] = datetime.fromisoformat(data["upload_date"])
                files.append(FileMetadata(**data))
            except Exception as e:
                print(f"Error loading metadata for {file_id}: {e}")
        return sorted(files, key=lambda x: x.upload_date, reverse=True)
    
    def get_file_content_path(self, file_id: str) -> Optional[Path]:
        """Get the file path for downloading."""
        if file_id in self._metadata:
            file_info = self._metadata[file_id]
            file_path = self.upload_dir / file_info["filename"]
            if file_path.exists():
                return file_path
        return None
    
    def file_exists(self, file_id: str) -> bool:
        """Check if a file exists."""
        return file_id in self._metadata

