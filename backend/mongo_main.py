

import os
import json
import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

import redis
import socketio
from dotenv import load_dotenv
from fastapi import FastAPI, Query, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from motor.motor_asyncio import AsyncIOMotorClient
from neo4j import GraphDatabase

load_dotenv()

# ---------------------------
# Config
# ---------------------------
PORT = int(os.getenv("PORT", "4000"))
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4j")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "traffic")

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
UPDATE_INTERVAL_SEC = float(os.getenv("UPDATE_INTERVAL_SEC", "1.0"))

# ---------------------------
# Clients
# ---------------------------
r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
mongo_client = AsyncIOMotorClient(MONGO_URI)
mongo_db = mongo_client[MONGO_DB]

# ---------------------------
# Socket.IO + FastAPI (single app only)
# ---------------------------
sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=CORS_ORIGINS if CORS_ORIGINS else "*")

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

async def ensure_mongo_indexes() -> None:
    await mongo_db.trips.create_index([("vehicleId", 1), ("endTime", -1)])
    await mongo_db.trips.create_index([("startTime", -1)])

@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    await ensure_mongo_indexes()
    task = asyncio.create_task(vehicle_broadcaster())
    yield
    # shutdown
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    try:
        neo4j_driver.close()
    except Exception:
        pass
    try:
        mongo_client.close()
    except Exception:
        pass

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS if CORS_ORIGINS else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# IMPORTANT: expose ASGI app with Socket.IO + FastAPI
asgi_app = socketio.ASGIApp(sio, other_asgi_app=app)

# ---------------------------
# Neo4j helpers (routing)
# ---------------------------
def snap_to_road(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    cypher = """
    MATCH (n:Node)
    WITH n, point({latitude: n.lat, longitude: n.lon}) AS p
    WITH n, p, point({latitude: $lat, longitude: $lon}) AS v
    RETURN n.id AS id, n.lat AS lat, n.lon AS lon, point.distance(p, v) AS dist
    ORDER BY dist ASC
    LIMIT 1
    """
    with neo4j_driver.session() as session:
        rec = session.run(cypher, lat=float(lat), lon=float(lon)).single()
        if not rec:
            return None
        return {"nodeId": rec["id"], "lat": rec["lat"], "lon": rec["lon"], "dist_m": rec["dist"]}

def compute_path(start_node_id: Any, end_node_id: Any, max_hops: int = 5000) -> List[Dict[str, Any]]:
    cypher = """
    MATCH (start:Node {id: $startId}), (end:Node {id: $endId})
    MATCH p = shortestPath((start)-[:ROAD*..$maxHops]->(end))
    UNWIND nodes(p) AS n
    RETURN n.id AS id, n.lat AS lat, n.lon AS lon
    """
    with neo4j_driver.session() as session:
        result = session.run(cypher, startId=start_node_id, endId=end_node_id, maxHops=int(max_hops))
        return [{"nodeId": rec["id"], "lat": rec["lat"], "lon": rec["lon"]} for rec in result]

# ---------------------------
# Mongo write helper
# ---------------------------
async def save_trip_history_end(
    vehicle_id: str,
    start_time: str,
    end_time: str,
    start_point: Dict[str, Any],
    end_point: Dict[str, Any],
    path_points: List[Dict[str, Any]],
    distance_m: Optional[float] = None,
    avg_speed_kmh: Optional[float] = None,
    events: Optional[List[Dict[str, Any]]] = None,
    mode: Optional[str] = None,
) -> Dict[str, Any]:
    doc = {
        "tripId": f"{vehicle_id}-{int(datetime.now(timezone.utc).timestamp())}",
        "vehicleId": vehicle_id,
        "mode": mode or "unknown",
        "startTime": start_time,
        "endTime": end_time,
        "start": start_point,
        "end": end_point,
        "path": path_points,
        "stats": {
            "distance_m": distance_m,
            "avg_speed_kmh": avg_speed_kmh,
            "points": len(path_points),
        },
        "events": events or [],
        "createdAt": now_iso(),
    }
    await mongo_db.trips.insert_one(doc)
    return doc

# ---------------------------
# Socket.IO events
# ---------------------------
@sio.event
async def connect(sid, environ):
    print(f"[socket] connect: {sid}")

@sio.event
async def disconnect(sid):
    print(f"[socket] disconnect: {sid}")

# ---------------------------
# API endpoints
# ---------------------------
@app.get("/health")
async def health():
    return {"ok": True, "time": now_iso(), "mongoDb": MONGO_DB}

@app.get("/api/mongo-test")
async def mongo_test():
    try:
        await mongo_db.command("ping")
        return {"ok": True, "mongoDb": MONGO_DB, "mongoUri": MONGO_URI}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Mongo ping failed: {repr(e)}")

@app.get("/api/trips")
async def get_trips(
    vehicleId: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
):
    try:
        q: Dict[str, Any] = {}
        if vehicleId:
            q["vehicleId"] = vehicleId

        cursor = mongo_db.trips.find(q).sort("endTime", -1).skip(skip).limit(limit)

        items = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])  # ObjectId -> str
            items.append(doc)

        total = await mongo_db.trips.count_documents(q)
        return jsonable_encoder({"total": total, "skip": skip, "limit": limit, "items": items})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"/api/trips failed: {repr(e)}")

@app.post("/api/trips")
async def create_trip(payload: dict = Body(...)):
    """
    Insert a hardcoded trip document into MongoDB (use Postman).
    """
    try:
        if not payload.get("vehicleId"):
            raise HTTPException(status_code=400, detail="vehicleId is required")

        payload.setdefault("createdAt", now_iso())
        payload.setdefault("startTime", now_iso())
        payload.setdefault("endTime", now_iso())
        payload.setdefault("mode", "unknown")

        if "path" in payload and isinstance(payload["path"], list):
            payload.setdefault("stats", {})
            payload["stats"].setdefault("points", len(payload["path"]))

        res = await mongo_db.trips.insert_one(payload)
        return jsonable_encoder({"ok": True, "insertedId": str(res.inserted_id)})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"POST /api/trips failed: {repr(e)}")

@app.post("/api/vehicles/spawn")
async def spawn_vehicle(payload: Dict[str, Any]):
    vehicle_id = payload.get("vehicleId")
    start = payload.get("start") or {}
    end = payload.get("end") or {}
    speed_kmh = float(payload.get("speedKmh", 30))
    mode = payload.get("mode", "unknown")

    if not vehicle_id:
        raise HTTPException(status_code=400, detail="vehicleId is required")
    if "lat" not in start or "lon" not in start or "lat" not in end or "lon" not in end:
        raise HTTPException(status_code=400, detail="start/end must include lat/lon")

    snapped_start = snap_to_road(float(start["lat"]), float(start["lon"]))
    snapped_end = snap_to_road(float(end["lat"]), float(end["lon"]))

    if not snapped_start or not snapped_end:
        raise HTTPException(status_code=500, detail="Neo4j snap_to_road failed (check graph + Node properties)")

    path = compute_path(snapped_start["nodeId"], snapped_end["nodeId"])
    if not path or len(path) < 2:
        raise HTTPException(status_code=500, detail="Neo4j compute_path returned empty/too short path")

    key = f"vehicle:{vehicle_id}"
    r.hset(
        key,
        mapping={
            "vehicle_id": vehicle_id,
            "mode": mode,
            "speed_kmh": str(speed_kmh),
            "path": json.dumps(path),
            "path_index": "0",
            "trip_start_time": now_iso(),
        },
    )
    r.expire(key, 3600)

    return {
        "ok": True,
        "vehicleId": vehicle_id,
        "snappedStart": snapped_start,
        "snappedEnd": snapped_end,
        "pathPoints": len(path),
    }

@app.post("/api/vehicles/stop")
async def stop_vehicle(payload: Dict[str, Any]):
    vehicle_id = payload.get("vehicleId")
    store_trip = bool(payload.get("storeTrip", True))
    if not vehicle_id:
        raise HTTPException(status_code=400, detail="vehicleId is required")

    key = f"vehicle:{vehicle_id}"
    data = r.hgetall(key)
    if not data:
        return {"ok": False, "detail": "vehicle not found in Redis"}

    if store_trip:
        path = json.loads(data.get("path", "[]"))
        if path:
            await save_trip_history_end(
                vehicle_id=vehicle_id,
                start_time=data.get("trip_start_time") or now_iso(),
                end_time=now_iso(),
                start_point=path[0],
                end_point=path[-1],
                path_points=path,
                distance_m=None,
                avg_speed_kmh=float(data.get("speed_kmh", "0") or 0),
                events=[{"ts": now_iso(), "type": "MANUAL_STOP"}],
                mode=data.get("mode"),
            )
    r.delete(key)
    return {"ok": True, "vehicleId": vehicle_id}

# ---------------------------
# Broadcaster: reads Redis live state, advances vehicles, emits to frontend
# ---------------------------
async def vehicle_broadcaster():
    while True:
        try:
            keys = r.keys("vehicle:*")
            vehicles_out = []

            for key in keys:
                data = r.hgetall(key)
                if not data:
                    continue

                vehicle_id = data.get("vehicle_id") or key.split("vehicle:", 1)[-1]
                mode = data.get("mode", "unknown")
                speed_kmh = float(data.get("speed_kmh", "0") or 0)

                path = json.loads(data.get("path", "[]"))
                if not path:
                    r.delete(key)
                    continue

                path_index = int(data.get("path_index", "0") or 0)
                trip_start_time = data.get("trip_start_time") or now_iso()

                # If vehicle reached end -> store trip to Mongo + remove from Redis
                if path_index >= len(path) - 1:
                    await save_trip_history_end(
                        vehicle_id=vehicle_id,
                        start_time=trip_start_time,
                        end_time=now_iso(),
                        start_point=path[0],
                        end_point=path[-1],
                        path_points=path,
                        distance_m=None,
                        avg_speed_kmh=speed_kmh,
                        events=[{"ts": now_iso(), "type": "ARRIVED"}],
                        mode=mode,
                    )
                    r.delete(key)
                    continue

                # advance vehicle
                path_index = min(path_index + 1, len(path) - 1)
                r.hset(key, "path_index", str(path_index))

                pt = path[path_index]
                vehicles_out.append(
                    {
                        "id": vehicle_id,
                        "lat": pt.get("lat"),
                        "lon": pt.get("lon"),
                        "nodeId": pt.get("nodeId"),
                        "speed": speed_kmh,
                        "mode": mode,
                        "pathIndex": path_index,
                        "pathLen": len(path),
                    }
                )

            await sio.emit("vehicles:update", vehicles_out)

        except Exception as e:
            print("[broadcaster] error:", repr(e))

        await asyncio.sleep(UPDATE_INTERVAL_SEC)
