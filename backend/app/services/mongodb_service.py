"""MongoDB service for metadata storage."""

import time
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.models import FileMetadata

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


class MongoDBService:
    """Service for managing file metadata in MongoDB."""
    
    def __init__(
        self, 
        connection_string: str,
        database_name: str = "file-search-db",
        collection_name: str = "files"
    ):
        """Initialize MongoDB service."""
        try:
            self.client = AsyncIOMotorClient(connection_string)
            self.database = self.client[database_name]
            self.collection = self.database[collection_name]
            
            logger.info(f"MongoDB initialized: database={database_name}, collection={collection_name}")
            
            # Create indexes for better query performance
            self._create_indexes()
        except Exception as e:
            logger.error(f"Failed to initialize MongoDB: {e}")
            raise
    
    def _create_indexes(self):
        """Create indexes for better query performance."""
        try:
            # Create index on id field (unique)
            self.collection.create_index("id", unique=True)
            
            # Create index on upload_date for sorting
            self.collection.create_index([("upload_date", -1)])
            
            # Create index on user_id for multi-tenancy (if needed)
            self.collection.create_index("user_id")
            
            logger.info("MongoDB indexes created successfully")
        except Exception as e:
            logger.warning(f"Failed to create indexes (may already exist): {e}")
    
    async def create_file_metadata(self, metadata: FileMetadata) -> FileMetadata:
        """Create file metadata document in MongoDB."""
        metadata_start = time.time()
        
        try:
            # Convert to dict
            doc = metadata.model_dump()
            
            # Ensure datetime is stored properly
            if isinstance(doc.get('upload_date'), datetime):
                doc['upload_date'] = doc['upload_date']
            
            # Add timestamp
            doc['created_at'] = datetime.utcnow()
            doc['updated_at'] = datetime.utcnow()
            
            # Insert document
            result = await self.collection.insert_one(doc)
            
            metadata_duration = time.time() - metadata_start
            logger.info(f"Metadata created in MongoDB in {metadata_duration*1000:.2f}ms")
            
            return metadata
            
        except DuplicateKeyError:
            logger.error(f"File metadata already exists: {metadata.id}")
            raise ValueError(f"File with ID {metadata.id} already exists")
        except PyMongoError as e:
            logger.error(f"Failed to create metadata in MongoDB: {e}")
            raise
    
    async def get_file_metadata(self, file_id: str) -> Optional[FileMetadata]:
        """Get metadata for a specific file."""
        try:
            doc = await self.collection.find_one({"id": file_id})
            
            if not doc:
                logger.warning(f"File metadata not found: {file_id}")
                return None
            
            # Remove MongoDB's _id field
            doc.pop('_id', None)
            doc.pop('created_at', None)
            doc.pop('updated_at', None)
            
            return FileMetadata(**doc)
            
        except PyMongoError as e:
            logger.error(f"Failed to get metadata from MongoDB: {e}")
            raise
    
    async def update_file_metadata(self, file_id: str, updates: Dict[str, Any]) -> Optional[FileMetadata]:
        """Update file metadata."""
        try:
            # Add updated timestamp
            updates['updated_at'] = datetime.utcnow()
            
            # Update document
            result = await self.collection.find_one_and_update(
                {"id": file_id},
                {"$set": updates},
                return_document=True
            )
            
            if not result:
                logger.warning(f"File metadata not found for update: {file_id}")
                return None
            
            # Remove MongoDB's _id field
            result.pop('_id', None)
            result.pop('created_at', None)
            result.pop('updated_at', None)
            
            logger.info(f"Metadata updated in MongoDB: {file_id}")
            return FileMetadata(**result)
            
        except PyMongoError as e:
            logger.error(f"Failed to update metadata in MongoDB: {e}")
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
        """Delete file metadata from MongoDB."""
        try:
            result = await self.collection.delete_one({"id": file_id})
            
            if result.deleted_count == 0:
                logger.warning(f"File metadata not found for deletion: {file_id}")
                return False
            
            logger.info(f"Metadata deleted from MongoDB: {file_id}")
            return True
            
        except PyMongoError as e:
            logger.error(f"Failed to delete metadata from MongoDB: {e}")
            raise
    
    async def get_all_files(self, user_id: Optional[str] = None) -> List[FileMetadata]:
        """Get metadata for all files, optionally filtered by user."""
        try:
            # Build query
            query = {}
            if user_id:
                query["user_id"] = user_id
            
            # Execute query with sorting
            cursor = self.collection.find(query).sort("upload_date", -1)
            
            # Convert to FileMetadata objects
            files = []
            async for doc in cursor:
                try:
                    # Remove MongoDB's _id field
                    doc.pop('_id', None)
                    doc.pop('created_at', None)
                    doc.pop('updated_at', None)
                    
                    files.append(FileMetadata(**doc))
                except Exception as e:
                    logger.error(f"Error parsing file metadata: {e}")
            
            return files
            
        except PyMongoError as e:
            logger.error(f"Failed to query files from MongoDB: {e}")
            raise
    
    def file_exists(self, file_id: str) -> bool:
        """Check if a file exists in MongoDB."""
        try:
            # Use count_documents for existence check (more efficient)
            import asyncio
            loop = asyncio.get_event_loop()
            count = loop.run_until_complete(
                self.collection.count_documents({"id": file_id}, limit=1)
            )
            return count > 0
        except PyMongoError as e:
            logger.error(f"Failed to check file existence: {e}")
            return False
    
    async def get_user_file_count(self, user_id: str) -> int:
        """Get count of files for a specific user."""
        try:
            count = await self.collection.count_documents({"user_id": user_id})
            return count
        except PyMongoError as e:
            logger.error(f"Failed to get user file count: {e}")
            return 0
    
    async def get_total_storage_size(self, user_id: Optional[str] = None) -> int:
        """Get total storage size in bytes, optionally for a specific user."""
        try:
            # Build aggregation pipeline
            pipeline = []
            
            if user_id:
                pipeline.append({"$match": {"user_id": user_id}})
            
            pipeline.append({
                "$group": {
                    "_id": None,
                    "total_size": {"$sum": "$file_size"}
                }
            })
            
            result = await self.collection.aggregate(pipeline).to_list(length=1)
            
            if result:
                return result[0].get("total_size", 0)
            return 0
            
        except PyMongoError as e:
            logger.error(f"Failed to get total storage size: {e}")
            return 0
    
    async def close(self):
        """Close MongoDB connection."""
        self.client.close()
        logger.info("MongoDB connection closed")

