from motor.motor_asyncio import AsyncIOMotorClient
from typing import Optional
from .config import get_settings

# Global database client
_database_client: Optional[AsyncIOMotorClient] = None

async def get_database_client() -> AsyncIOMotorClient:
    """Get or create MongoDB client"""
    global _database_client
    
    if _database_client is None:
        settings = get_settings()
        _database_client = AsyncIOMotorClient(settings.mongodb_url)
    
    return _database_client

async def get_database():
    """Get database instance"""
    client = await get_database_client()
    settings = get_settings()
    return client[settings.database_name]

async def get_collection(collection_name: str):
    """Get collection instance"""
    db = await get_database()
    return db[collection_name]

async def close_database():
    """Close database connection"""
    global _database_client
    
    if _database_client:
        _database_client.close()
        _database_client = None
