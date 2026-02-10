import asyncio
import redis
import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Redis connection
r = redis.Redis(host="localhost", port=6379, decode_responses=True)

# Socket.IO server
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*"
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Socket.IO on FastAPI
app.mount("/", socketio.ASGIApp(sio, other_asgi_app=app))


@sio.event
async def connect(sid, environ):
    print("Client connected:", sid)


@sio.event
async def disconnect(sid):
    print("Client disconnected:", sid)


async def vehicle_broadcaster():
    while True:
        vehicles = []

        for key in r.scan_iter("vehicle:*"):
            data = r.hgetall(key)

            vehicles.append({
                "id": data["vehicle_id"],  # frontend expects `id`
                  "mode": "car", 
                "lat": float(data["latitude"]),
                "lon": float(data["longitude"]),
                "speed": int(data["speed_kmh"]),
                "telemetry": {
                    "lat": float(data["latitude"]),
                    "lon": float(data["longitude"]),
                    "speed": int(data["speed_kmh"])
                }
            })

        await sio.emit("vehicles:update", vehicles)
        await asyncio.sleep(1)  # update every second


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(vehicle_broadcaster())
