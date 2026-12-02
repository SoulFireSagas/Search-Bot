# database/mongo.py
from motor.motor_asyncio import AsyncIOMotorClient
from config import DB_URI

_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        if not DB_URI:
            raise RuntimeError("DATABASE_URL is not set.")
        _client = AsyncIOMotorClient(DB_URI)
    return _client


def close_client():
    global _client
    if _client is not None:
        try:
            _client.close()
        finally:
            _client = None
