# backend/db_mongo.py
import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "traffic")

_client: AsyncIOMotorClient | None = None

def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGO_URI)
    return _client

def get_db():
    return get_client()[MONGO_DB]

async def ensure_indexes():
    db = get_db()
    # trips collection indexes for fast UI queries
    await db.trips.create_index([("vehicleId", 1), ("endTime", -1)])
    await db.trips.create_index([("startTime", -1)])
