

import os
import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager
import math

import redis.asyncio as redis
import socketio
from dotenv import load_dotenv
from fastapi import FastAPI, Query, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "traffic")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

UPDATE_INTERVAL_SEC = float(os.getenv("UPDATE_INTERVAL_SEC", "1.0"))

# End conditions (keep them lenient for now)
TRIP_STOP_SEC = int(os.getenv("TRIP_STOP_SEC", "20"))
TRIP_INACTIVE_SEC = int(os.getenv("TRIP_INACTIVE_SEC", "20"))
TRIP_MIN_POINTS = int(os.getenv("TRIP_MIN_POINTS", "3"))
TRIP_MIN_DISTANCE_M = float(os.getenv("TRIP_MIN_DISTANCE_M", "0"))

# NEW: chunk trips even if they never end
TRIP_CHUNK_SEC = int(os.getenv("TRIP_CHUNK_SEC", "30"))  # store every 30 sec

# IMPORTANT: if your keys are not vehicle:*, change this:
REDIS_KEY_PATTERN = os.getenv("REDIS_KEY_PATTERN", "vehicle:*")

r = redis.from_url(REDIS_URL, decode_responses=True)
mongo_client = AsyncIOMotorClient(MONGO_URI)
mongo_db = mongo_client[MONGO_DB]

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=CORS_ORIGINS if CORS_ORIGINS else "*")

def now_dt() -> datetime:
    return datetime.now(timezone.utc)

def now_iso() -> str:
    return now_dt().isoformat()

async def ensure_indexes():
    await mongo_db.trips.create_index([("vehicleId", 1), ("endTime", -1)])
    await mongo_db.trips.create_index([("startTime", -1)])

def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

_active_trips: Dict[str, Dict[str, Any]] = {}
_trip_lock = asyncio.Lock()

async def store_trip(vehicle_id: str, reason: str) -> None:
    async with _trip_lock:
        trip = _active_trips.get(vehicle_id)

        if not trip:
            return

        points: List[Dict[str, Any]] = trip.get("points", [])
        distance_m = float(trip.get("distanceM", 0.0))

        if len(points) < TRIP_MIN_POINTS or distance_m < TRIP_MIN_DISTANCE_M:
            return

        start_time: datetime = trip["startTime"]
        end_time = now_dt()
        duration_sec = int((end_time - start_time).total_seconds())

        start_pt = trip["start"]
        last_pt = trip["last"]

        doc = {
            "vehicleId": vehicle_id,
            "mode": trip.get("mode", "car"),
            "reason": reason,
            "startTime": start_time.isoformat(),
            "endTime": end_time.isoformat(),
            "durationSec": duration_sec,
            "distanceKm": round(distance_m / 1000.0, 3),
            "start": start_pt,
            "end": {"lat": last_pt["lat"], "lon": last_pt["lon"]},
            "points": points,
            "createdAt": now_iso(),
        }

    try:
        await mongo_db.trips.insert_one(doc)
        print(f"[trip] stored {vehicle_id} reason={reason} points={len(doc['points'])} distKm={doc['distanceKm']}")
    except Exception as e:
        print("[trip] Mongo insert failed:", repr(e))

async def end_trip(vehicle_id: str, reason: str) -> None:
    await store_trip(vehicle_id, reason)
    async with _trip_lock:
        _active_trips.pop(vehicle_id, None)

async def update_trip_from_vehicle(v: Dict[str, Any]) -> None:
    vehicle_id = v["id"]
    lat = float(v["lat"])
    lon = float(v["lon"])
    speed = float(v.get("speed", 0))
    mode = v.get("mode", "car")
    t = now_dt()

    async with _trip_lock:
        trip = _active_trips.get(vehicle_id)
        if not trip:
            trip = {
                "vehicleId": vehicle_id,
                "mode": mode,
                "startTime": t,
                "start": {"lat": lat, "lon": lon},
                "last": {"lat": lat, "lon": lon, "t": t},
                "distanceM": 0.0,
                "points": [],
                "lastSeen": t,
                "stoppedSince": t if speed <= 0.1 else None,
                "chunkStart": t,  
            }
            _active_trips[vehicle_id] = trip

        last = trip["last"]
        dist = haversine_m(last["lat"], last["lon"], lat, lon)
        if dist > 0:
            trip["distanceM"] = float(trip["distanceM"]) + dist

        trip["last"] = {"lat": lat, "lon": lon, "t": t}
        trip["lastSeen"] = t

        trip["points"].append({"ts": t.isoformat(), "lat": lat, "lon": lon, "speedKmh": int(round(speed))})

        if speed <= 0.1:
            if trip["stoppedSince"] is None:
                trip["stoppedSince"] = t
        else:
            trip["stoppedSince"] = None

async def sweep_trips() -> None:
    now = now_dt()
    to_end: List[tuple[str, str]] = []
    to_chunk: List[str] = []

    async with _trip_lock:
        for vehicle_id, trip in list(_active_trips.items()):
            last_seen: datetime = trip.get("lastSeen", now)
            stopped_since: Optional[datetime] = trip.get("stoppedSince")
            chunk_start: datetime = trip.get("chunkStart", trip["startTime"])

            if (now - last_seen).total_seconds() >= TRIP_INACTIVE_SEC:
                to_end.append((vehicle_id, f"inactive_{TRIP_INACTIVE_SEC}s"))
                continue

            if stopped_since is not None and (now - stopped_since).total_seconds() >= TRIP_STOP_SEC:
                to_end.append((vehicle_id, f"stopped_{TRIP_STOP_SEC}s"))
                continue

            # chunking: store periodically even if trip never ends
            if (now - chunk_start).total_seconds() >= TRIP_CHUNK_SEC:
                to_chunk.append(vehicle_id)
                trip["chunkStart"] = now

    for vid in to_chunk:
        await store_trip(vid, f"chunk_{TRIP_CHUNK_SEC}s")

    for vid, reason in to_end:
        await end_trip(vid, reason)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_indexes()
    task = asyncio.create_task(vehicle_broadcaster())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    mongo_client.close()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS if CORS_ORIGINS else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

asgi_app = socketio.ASGIApp(sio, other_asgi_app=app)

@sio.event
async def connect(sid, environ):
    print("[socket] connected:", sid)

@sio.event
async def disconnect(sid):
    print("[socket] disconnected:", sid)

async def vehicle_broadcaster():
    while True:
        try:
            vehicles: List[Dict[str, Any]] = []
            async for key in r.scan_iter(match=REDIS_KEY_PATTERN):
                data = await r.hgetall(key)
                if not data:
                    continue

                vehicle_id = data.get("vehicle_id") or key.split(":", 1)[-1]
                lat = data.get("latitude")
                lon = data.get("longitude")
                speed = data.get("speed_kmh", "0")

                if lat is None or lon is None:
                    continue

                v = {
                    "id": vehicle_id,
                    "mode": data.get("mode", "car"),
                    "lat": float(lat),
                    "lon": float(lon),
                    "speed": int(float(speed)),
                    "telemetry": {"lat": float(lat), "lon": float(lon), "speed": int(float(speed)),"ts":now_iso()},
                }

                vehicles.append(v)
                await update_trip_from_vehicle(v)

            await sweep_trips()
            await sio.emit("vehicles:update", vehicles)

        except Exception as e:
            print("[broadcaster] error:", repr(e))

        await asyncio.sleep(UPDATE_INTERVAL_SEC)

@app.get("/health")
async def health():
    return {
        "ok": True,
        "time": now_iso(),
        "mongoDb": MONGO_DB,
        "redisUrl": REDIS_URL,
        "corsOrigins": CORS_ORIGINS,
        "redisPattern": REDIS_KEY_PATTERN,
        "trip": {
            "stopSec": TRIP_STOP_SEC,
            "inactiveSec": TRIP_INACTIVE_SEC,
            "minPoints": TRIP_MIN_POINTS,
            "minDistanceM": TRIP_MIN_DISTANCE_M,
            "chunkSec": TRIP_CHUNK_SEC,
        },
    }

@app.get("/api/mongo-test")
async def mongo_test():
    try:
        await mongo_db.command("ping")
        return {"ok": True, "db": MONGO_DB}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Mongo ping failed: {repr(e)}")

@app.get("/api/debug/redis")
async def debug_redis():
    keys = []
    async for k in r.scan_iter(match=REDIS_KEY_PATTERN):
        keys.append(k)
        if len(keys) >= 5:
            break
    sample = {}
    if keys:
        sample = await r.hgetall(keys[0])
    return {"pattern": REDIS_KEY_PATTERN, "keys": keys, "sampleFirstKeyFields": sample}

@app.get("/api/debug/active-trips")
async def debug_active_trips():
    async with _trip_lock:
        snap = {}
        for vid, t in _active_trips.items():
            snap[vid] = {
                "mode": t.get("mode"),
                "points": len(t.get("points", [])),
                "distanceM": round(float(t.get("distanceM", 0.0)), 2),
                "startTime": t.get("startTime").isoformat() if t.get("startTime") else None,
                "lastSeen": t.get("lastSeen").isoformat() if t.get("lastSeen") else None,
            }
        return snap

@app.get("/api/trips")
async def get_trips(
    vehicleId: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
):
    q: Dict[str, Any] = {}
    if vehicleId:
        q["vehicleId"] = vehicleId

    cursor = mongo_db.trips.find(q).sort("endTime", -1).skip(skip).limit(limit)

    items = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        items.append(doc)

    total = await mongo_db.trips.count_documents(q)
    return jsonable_encoder({"total": total, "skip": skip, "limit": limit, "items": items})

@app.post("/api/trips")
async def create_trip(payload: dict = Body(...)):
    if not payload.get("vehicleId"):
        raise HTTPException(status_code=400, detail="vehicleId is required")

    payload.setdefault("startTime", now_iso())
    payload.setdefault("endTime", now_iso())
    payload.setdefault("mode", "unknown")
    payload.setdefault("createdAt", now_iso())

    res = await mongo_db.trips.insert_one(payload)
    return {"ok": True, "insertedId": str(res.inserted_id)}
