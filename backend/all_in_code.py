import asyncio
import json
import redis
import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase

# =========================
# CONFIG
# =========================

REDIS_HOST = "localhost"
REDIS_PORT = 6379

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "neo4j123"

UPDATE_INTERVAL = 3  # seconds

# =========================
# CONNECTIONS
# =========================

# Redis
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

# Neo4j
driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD)
)

# Socket.IO
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*"
)

# FastAPI
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/", socketio.ASGIApp(sio, other_asgi_app=app))

# =========================
# SOCKET EVENTS
# =========================

@sio.event
async def connect(sid, environ):
    print("Client connected:", sid)

@sio.event
async def disconnect(sid):
    print("Client disconnected:", sid)

# =========================
# NEO4J HELPERS
# =========================

def snap_to_road(lat, lon):
    query = """
    MATCH (n:Node)
    WITH n,
         point({latitude: n.lat, longitude: n.lon}) AS roadPoint,
         point({latitude: $lat, longitude: $lon}) AS vehiclePoint
    RETURN n.id AS nodeId, n.lat AS lat, n.lon AS lon
    ORDER BY point.distance(roadPoint, vehiclePoint)
    LIMIT 1
    """
    with driver.session() as session:
        record = session.run(query, lat=lat, lon=lon).single()
        return record["nodeId"], record["lat"], record["lon"]

def compute_path(start_node, end_node):
    query = """
    MATCH (start:Node {id: $start}),
          (end:Node {id: $end})
    MATCH p = shortestPath((start)-[:ROAD*]->(end))
    UNWIND nodes(p) AS n
    RETURN n.id AS nodeId, n.lat AS lat, n.lon AS lon
    """
    with driver.session() as session:
        result = session.run(query, start=start_node, end=end_node)
        return [
            {"id": r["nodeId"], "lat": r["lat"], "lon": r["lon"]}
            for r in result
        ]

# =========================
# VEHICLE CREATION
# =========================

def create_vehicle(
    vehicle_id,
    start_lat,
    start_lon,
    end_lat,
    end_lon,
    speed_kmh
):
    start_node, _, _ = snap_to_road(start_lat, start_lon)
    end_node, _, _ = snap_to_road(end_lat, end_lon)

    path = compute_path(start_node, end_node)

    if not path:
        print(f"No path found for vehicle {vehicle_id}")
        return

    r.hset(
        f"vehicle:{vehicle_id}",
        mapping={
            "vehicle_id": vehicle_id,
            "path": json.dumps(path),
            "path_index": 0,
            "speed_kmh": speed_kmh
        }
    )

    print(f"Vehicle {vehicle_id} created with path length {len(path)}")

# =========================
# VEHICLE BROADCASTER
# =========================

async def vehicle_broadcaster():
    while True:
        vehicles = []

        for key in r.scan_iter("vehicle:*"):
            data = r.hgetall(key)

            path = json.loads(data["path"])
            idx = int(data["path_index"])
            speed = int(data["speed_kmh"])

            # Move forward on road
            if idx < len(path) - 1:
                idx += 1
                r.hset(key, "path_index", idx)

            node = path[idx]

            vehicles.append({
                "id": data["vehicle_id"],
                "mode": "car",
                "lat": node["lat"],
                "lon": node["lon"],
                "speed": speed,
                "telemetry": {
                    "lat": node["lat"],
                    "lon": node["lon"],
                    "speed": speed
                }
            })

        await sio.emit("vehicles:update", vehicles)
        await asyncio.sleep(UPDATE_INTERVAL)

# =========================
# STARTUP
# =========================

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(vehicle_broadcaster())

    # 🔥 CREATE A TEST VEHICLE (REMOVE LATER)
    create_vehicle(
        vehicle_id="V1",
        start_lat=12.9716,
        start_lon=77.5946,
        end_lat=12.9760,
        end_lon=77.6000,
        speed_kmh=40
    )
