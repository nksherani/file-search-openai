"""Azure Blob Storage manager for file uploads."""

import uuid
import time
import logging
from datetime import datetime, timedelta
from typing import Optional, BinaryIO
from pathlib import Path
from io import BytesIO

from azure.storage.blob import BlobServiceClient, BlobClient, ContainerClient, generate_blob_sas, BlobSasPermissions
from azure.core.exceptions import ResourceNotFoundError, AzureError

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


class AzureBlobManager:
    """Service for managing file storage in Azure Blob Storage."""
    
    def __init__(self, connection_string: str, container_name: str):
        """Initialize Azure Blob Storage manager."""
        try:
            self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
            self.container_name = container_name
            self.container_client = self.blob_service_client.get_container_client(container_name)
            
            # Create container if it doesn't exist
            self._ensure_container_exists()
            logger.info(f"Azure Blob Storage initialized: container={container_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Azure Blob Storage: {e}")
            raise
    
    def _ensure_container_exists(self):
        """Create container if it doesn't exist."""
        try:
            self.container_client.create_container()
            logger.info(f"Created container: {self.container_name}")
        except Exception as e:
            # Container already exists
            logger.info(f"Container already exists: {self.container_name}")
    
    def generate_file_id(self) -> str:
        """Generate unique file ID."""
        return str(uuid.uuid4())
    
    def _get_blob_name(self, file_id: str, filename: str) -> str:
        """Generate blob name from file ID and filename."""
        extension = Path(filename).suffix
        return f"{file_id}{extension}"
    
    async def save_file(
        self, 
        file_id: str, 
        filename: str, 
        content: bytes
    ) -> str:
        """
        Save uploaded file to Azure Blob Storage.
        Returns the blob name.
        """
        save_start = time.time()
        blob_name = self._get_blob_name(file_id, filename)
        logger.info(f"Saving file to Azure Blob Storage: {blob_name}")
        
        try:
            # Upload file to blob storage
            write_start = time.time()
            blob_client = self.container_client.get_blob_client(blob_name)
            
            # Upload with metadata
            blob_client.upload_blob(
                content,
                overwrite=True,
                metadata={
                    "original_filename": filename,
                    "file_id": file_id,
                    "upload_date": datetime.utcnow().isoformat()
                }
            )
            
            write_duration = time.time() - write_start
            if write_duration > 0:
                mb_per_sec = len(content)/(1024*1024)/write_duration
                logger.info(f"File uploaded to blob storage in {write_duration*1000:.2f}ms ({mb_per_sec:.2f} MB/s)")
            else:
                logger.info(f"File uploaded to blob storage in <1ms")
            
            total_duration = time.time() - save_start
            logger.info(f"Total save_file time: {total_duration*1000:.2f}ms")
            
            return blob_name
            
        except AzureError as e:
            logger.error(f"Failed to upload file to Azure Blob Storage: {e}")
            raise
    
    async def get_file(self, file_id: str, filename: str) -> Optional[bytes]:
        """Download file from Azure Blob Storage."""
        blob_name = self._get_blob_name(file_id, filename)
        
        try:
            blob_client = self.container_client.get_blob_client(blob_name)
            download_stream = blob_client.download_blob()
            return download_stream.readall()
        except ResourceNotFoundError:
            logger.warning(f"Blob not found: {blob_name}")
            return None
        except AzureError as e:
            logger.error(f"Failed to download file from Azure Blob Storage: {e}")
            raise
    
    async def delete_file(self, file_id: str, filename: str) -> bool:
        """Delete file from Azure Blob Storage."""
        blob_name = self._get_blob_name(file_id, filename)
        
        try:
            blob_client = self.container_client.get_blob_client(blob_name)
            blob_client.delete_blob()
            logger.info(f"Deleted blob: {blob_name}")
            return True
        except ResourceNotFoundError:
            logger.warning(f"Blob not found for deletion: {blob_name}")
            return False
        except AzureError as e:
            logger.error(f"Failed to delete file from Azure Blob Storage: {e}")
            raise
    
    async def get_file_url(
        self, 
        file_id: str, 
        filename: str,
        expiry_hours: int = 1
    ) -> str:
        """
        Generate a SAS URL for temporary file access.
        """
        blob_name = self._get_blob_name(file_id, filename)
        blob_client = self.container_client.get_blob_client(blob_name)
        
        # Generate SAS token
        sas_token = generate_blob_sas(
            account_name=self.blob_service_client.account_name,
            container_name=self.container_name,
            blob_name=blob_name,
            account_key=self.blob_service_client.credential.account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.utcnow() + timedelta(hours=expiry_hours)
        )
        
        return f"{blob_client.url}?{sas_token}"
    
    def file_exists(self, file_id: str, filename: str) -> bool:
        """Check if a file exists in blob storage."""
        blob_name = self._get_blob_name(file_id, filename)
        
        try:
            blob_client = self.container_client.get_blob_client(blob_name)
            return blob_client.exists()
        except AzureError as e:
            logger.error(f"Failed to check blob existence: {e}")
            return False
    
    async def get_file_stream(self, file_id: str, filename: str) -> Optional[BytesIO]:
        """Get file as stream for processing."""
        content = await self.get_file(file_id, filename)
        if content:
            return BytesIO(content)
        return None

