# import asyncio
# import json
# import redis
# import socketio
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from neo4j import GraphDatabase
# from datetime import datetime, timezone
# from db_mongo import get_db, ensure_indexes


# # =========================
# # CONFIG
# # =========================

# REDIS_HOST = "localhost"
# REDIS_PORT = 6379

# NEO4J_URI = "bolt://localhost:7687"
# NEO4J_USER = "neo4j"
# NEO4J_PASSWORD = "password"

# UPDATE_INTERVAL = 1  # seconds
# SPAWN_INTERVAL = 2   # seconds between vehicle spawns
# PATH_OFFSET_STEP = 5 # spacing between vehicles on same path

# # =========================
# # CONNECTIONS
# # =========================

# # Redis
# r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

# # Neo4j
# driver = GraphDatabase.driver(
#     NEO4J_URI,
#     auth=(NEO4J_USER, NEO4J_PASSWORD)
# )

# # Socket.IO
# sio = socketio.AsyncServer(
#     async_mode="asgi",
#     cors_allowed_origins="*"
# )

# # FastAPI
# app = FastAPI()

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# app.mount("/", socketio.ASGIApp(sio, other_asgi_app=app))

# # =========================
# # SOCKET EVENTS
# # =========================

# @sio.event
# async def connect(sid, environ):
#     print("Client connected:", sid)

# @sio.event
# async def disconnect(sid):
#     print("Client disconnected:", sid)

# # =========================
# # NEO4J HELPERS
# # =========================

# def snap_to_road(lat, lon):
#     query = """
#     MATCH (n:Node)
#     WITH n,
#          point({latitude: n.lat, longitude: n.lon}) AS roadPoint,
#          point({latitude: $lat, longitude: $lon}) AS vehiclePoint
#     RETURN n.id AS nodeId, n.lat AS lat, n.lon AS lon
#     ORDER BY point.distance(roadPoint, vehiclePoint)
#     LIMIT 1
#     """
#     with driver.session() as session:
#         record = session.run(query, lat=lat, lon=lon).single()
#         return record["nodeId"], record["lat"], record["lon"]

# def compute_path(start_node, end_node):
#     query = """
#     MATCH (start:Node {id: $start}),
#           (end:Node {id: $end})
#     MATCH p = shortestPath((start)-[:ROAD*]->(end))
#     UNWIND nodes(p) AS n
#     RETURN n.id AS nodeId, n.lat AS lat, n.lon AS lon
#     """
#     with driver.session() as session:
#         result = session.run(query, start=start_node, end=end_node)
#         return [
#             {"id": r["nodeId"], "lat": r["lat"], "lon": r["lon"]}
#             for r in result
#         ]

# # =========================
# # VEHICLE CREATION
# # =========================

# def create_vehicle(
#     vehicle_id,
#     start_lat,
#     start_lon,
#     end_lat,
#     end_lon,
#     speed_kmh,
#     start_index
# ):
#     start_node, _, _ = snap_to_road(start_lat, start_lon)
#     end_node, _, _ = snap_to_road(end_lat, end_lon)

#     path = compute_path(start_node, end_node)

#     if not path:
#         print(f"No path found for vehicle {vehicle_id}")
#         return

#     start_index = min(start_index, len(path) - 1)

#     r.hset(
#         f"vehicle:{vehicle_id}",
#         mapping={
#             "vehicle_id": vehicle_id,
#             "path": json.dumps(path),
#             "path_index": start_index,
#             "speed_kmh": speed_kmh
#         }
#     )

#     print(f"Spawned {vehicle_id} at path index {start_index}")

# # =========================
# # VEHICLE SPAWNER (ANTI-CLUSTERING)
# # =========================

# async def spawn_vehicles():
#     routes = [
#         # Different realistic routes (change freely)
#         (12.9716, 77.5946, 12.9760, 77.6000),
#         (12.9702, 77.5931, 12.9785, 77.6015),
#         (12.9695, 77.5920, 12.9750, 77.5988),
#     ]

#     vehicle_count = 0

#     while True:
#         route = routes[vehicle_count % len(routes)]

#         create_vehicle(
#             vehicle_id=f"V{vehicle_count}",
#             start_lat=route[0],
#             start_lon=route[1],
#             end_lat=route[2],
#             end_lon=route[3],
#             speed_kmh=40,
#             start_index=vehicle_count * PATH_OFFSET_STEP
#         )

#         vehicle_count += 1
#         await asyncio.sleep(SPAWN_INTERVAL)

# # =========================
# # VEHICLE BROADCASTER
# # =========================

# async def vehicle_broadcaster():
#     while True:
#         vehicles = []

#         for key in r.scan_iter("vehicle:*"):
#             data = r.hgetall(key)

#             path = json.loads(data["path"])
#             idx = int(data["path_index"])
#             speed = int(data["speed_kmh"])

#             if idx < len(path) - 1:
#                 idx += 1
#                 r.hset(key, "path_index", idx)

#             node = path[idx]

#             vehicles.append({
#                 "id": data["vehicle_id"],
#                 "mode": "car",
#                 "lat": node["lat"],
#                 "lon": node["lon"],
#                 "speed": speed,
#                 "telemetry": {
#                     "lat": node["lat"],
#                     "lon": node["lon"],
#                     "speed": speed
#                 }
#             })

#         await sio.emit("vehicles:update", vehicles)
#         await asyncio.sleep(UPDATE_INTERVAL)

# # =========================
# # STARTUP
# # =========================

# @app.on_event("startup")
# async def startup_event():
#     asyncio.create_task(vehicle_broadcaster())
#     asyncio.create_task(spawn_vehicles())


# backend/main.py
# FastAPI + Socket.IO (ASGI) + Redis (live state) + Neo4j (routing) + MongoDB (trip history)
#
# Run:
#   pip install fastapi uvicorn "python-socketio[asgi]" redis neo4j motor python-dotenv
#   uvicorn main:asgi_app --host 0.0.0.0 --port 4000
#
# Env (.env):
#   PORT=4000
#   REDIS_URL=redis://localhost:6379/0
#   NEO4J_URI=bolt://localhost:7687
#   NEO4J_USER=neo4j
#   NEO4J_PASSWORD=yourpassword
#   MONGO_URI=mongodb://localhost:27017
#   MONGO_DB=traffic
#   CORS_ORIGINS=http://localhost:5173,http://localhost:3000


