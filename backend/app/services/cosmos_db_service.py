"""Azure Cosmos DB service for metadata storage."""

import time
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any

from azure.cosmos import CosmosClient, PartitionKey, exceptions
from azure.cosmos.container import ContainerProxy

from app.models import FileMetadata

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


class CosmosDBService:
    """Service for managing file metadata in Azure Cosmos DB."""
    
    def __init__(
        self, 
        endpoint: str, 
        key: str, 
        database_name: str,
        container_name: str
    ):
        """Initialize Cosmos DB service."""
        try:
            self.client = CosmosClient(endpoint, key)
            self.database_name = database_name
            self.container_name = container_name
            
            # Create database if it doesn't exist
            self.database = self.client.create_database_if_not_exists(id=database_name)
            
            # Create container if it doesn't exist
            self.container = self.database.create_container_if_not_exists(
                id=container_name,
                partition_key=PartitionKey(path="/id"),
                offer_throughput=400  # Minimum RU/s for serverless
            )
            
            logger.info(f"Cosmos DB initialized: database={database_name}, container={container_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Cosmos DB: {e}")
            raise
    
    async def create_file_metadata(self, metadata: FileMetadata) -> FileMetadata:
        """Create file metadata document in Cosmos DB."""
        metadata_start = time.time()
        
        try:
            # Convert to dict and ensure datetime is ISO format
            doc = metadata.model_dump()
            doc['upload_date'] = metadata.upload_date.isoformat() if isinstance(metadata.upload_date, datetime) else metadata.upload_date
            
            # Add Cosmos DB specific fields
            doc['_ts'] = int(datetime.utcnow().timestamp())
            
            # Create document
            created_doc = self.container.create_item(body=doc)
            
            metadata_duration = time.time() - metadata_start
            logger.info(f"Metadata created in Cosmos DB in {metadata_duration*1000:.2f}ms")
            
            return FileMetadata(**created_doc)
            
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to create metadata in Cosmos DB: {e}")
            raise
    
    async def get_file_metadata(self, file_id: str) -> Optional[FileMetadata]:
        """Get metadata for a specific file."""
        try:
            doc = self.container.read_item(item=file_id, partition_key=file_id)
            
            # Convert upload_date string back to datetime
            if isinstance(doc.get('upload_date'), str):
                doc['upload_date'] = datetime.fromisoformat(doc['upload_date'].replace('Z', '+00:00'))
            
            return FileMetadata(**doc)
            
        except exceptions.CosmosResourceNotFoundError:
            logger.warning(f"File metadata not found: {file_id}")
            return None
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to get metadata from Cosmos DB: {e}")
            raise
    
    async def update_file_metadata(self, file_id: str, updates: Dict[str, Any]) -> Optional[FileMetadata]:
        """Update file metadata."""
        try:
            # Read current document
            doc = self.container.read_item(item=file_id, partition_key=file_id)
            
            # Apply updates
            doc.update(updates)
            doc['_ts'] = int(datetime.utcnow().timestamp())
            
            # Replace document
            updated_doc = self.container.replace_item(item=file_id, body=doc)
            
            # Convert upload_date string back to datetime
            if isinstance(updated_doc.get('upload_date'), str):
                updated_doc['upload_date'] = datetime.fromisoformat(updated_doc['upload_date'].replace('Z', '+00:00'))
            
            logger.info(f"Metadata updated in Cosmos DB: {file_id}")
            return FileMetadata(**updated_doc)
            
        except exceptions.CosmosResourceNotFoundError:
            logger.warning(f"File metadata not found for update: {file_id}")
            return None
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to update metadata in Cosmos DB: {e}")
            raise
    
    async def update_chunk_count(self, file_id: str, chunk_count: int) -> bool:
        """Update the chunk count for a file."""
        try:
            result = await self.update_file_metadata(file_id, {"chunk_count": chunk_count})
            return result is not None
        except Exception as e:
            logger.error(f"Failed to update chunk count: {e}")
            return False
    
    async def delete_file_metadata(self, file_id: str) -> bool:
        """Delete file metadata from Cosmos DB."""
        try:
            self.container.delete_item(item=file_id, partition_key=file_id)
            logger.info(f"Metadata deleted from Cosmos DB: {file_id}")
            return True
            
        except exceptions.CosmosResourceNotFoundError:
            logger.warning(f"File metadata not found for deletion: {file_id}")
            return False
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to delete metadata from Cosmos DB: {e}")
            raise
    
    async def get_all_files(self, user_id: Optional[str] = None) -> List[FileMetadata]:
        """Get metadata for all files, optionally filtered by user."""
        try:
            # Build query
            if user_id:
                query = "SELECT * FROM c WHERE c.user_id = @user_id ORDER BY c.upload_date DESC"
                parameters = [{"name": "@user_id", "value": user_id}]
            else:
                query = "SELECT * FROM c ORDER BY c.upload_date DESC"
                parameters = None
            
            # Execute query
            items = list(self.container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True
            ))
            
            # Convert to FileMetadata objects
            files = []
            for item in items:
                try:
                    # Convert upload_date string back to datetime
                    if isinstance(item.get('upload_date'), str):
                        item['upload_date'] = datetime.fromisoformat(item['upload_date'].replace('Z', '+00:00'))
                    
                    files.append(FileMetadata(**item))
                except Exception as e:
                    logger.error(f"Error parsing file metadata: {e}")
            
            return files
            
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to query files from Cosmos DB: {e}")
            raise
    
    def file_exists(self, file_id: str) -> bool:
        """Check if a file exists in Cosmos DB."""
        try:
            self.container.read_item(item=file_id, partition_key=file_id)
            return True
        except exceptions.CosmosResourceNotFoundError:
            return False
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to check file existence: {e}")
            return False
    
    async def get_user_file_count(self, user_id: str) -> int:
        """Get count of files for a specific user."""
        try:
            query = "SELECT VALUE COUNT(1) FROM c WHERE c.user_id = @user_id"
            parameters = [{"name": "@user_id", "value": user_id}]
            
            items = list(self.container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True
            ))
            
            return items[0] if items else 0
            
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to get user file count: {e}")
            return 0
    
    async def get_total_storage_size(self, user_id: Optional[str] = None) -> int:
        """Get total storage size in bytes, optionally for a specific user."""
        try:
            if user_id:
                query = "SELECT VALUE SUM(c.file_size) FROM c WHERE c.user_id = @user_id"
                parameters = [{"name": "@user_id", "value": user_id}]
            else:
                query = "SELECT VALUE SUM(c.file_size) FROM c"
                parameters = None
            
            items = list(self.container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True
            ))
            
            return items[0] if items and items[0] else 0
            
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to get total storage size: {e}")
            return 0

