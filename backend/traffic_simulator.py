import time
import random
import math
import redis

# =========================
# CONFIG
# =========================
REDIS_HOST = "localhost"
REDIS_PORT = 6379

VEHICLE_COUNT = 30
TICK_SECONDS = 1.0

BASE_MIN_GAP = 0.03     # spacing along corridor (0–1)
TTL_SECONDS = 30

# =========================
# REDIS
# =========================
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

# =========================
# STUTTGART CORRIDORS (POLYLINES)
# =========================
# Each corridor is a list of (lat, lon) points approximating a major road.
CORRIDORS = [
    # Hauptbahnhof -> Schlossplatz -> Charlottenplatz
    [
        (48.7830, 9.1815),
        (48.7805, 9.1798),
        (48.7780, 9.1820),
        (48.7755, 9.1860),
    ],
    # Bad Cannstatt -> Neckartor -> Charlottenplatz
    [
        (48.7905, 9.2070),
        (48.7870, 9.2000),
        (48.7820, 9.1920),
        (48.7780, 9.1860),
    ],
    # Vaihingen -> Innenstadt
    [
        (48.7485, 9.1085),
        (48.7580, 9.1300),
        (48.7680, 9.1550),
        (48.7760, 9.1750),
    ],
    # Feuerbach -> Innenstadt
    [
        (48.8090, 9.1570),
        (48.7980, 9.1640),
        (48.7880, 9.1720),
        (48.7805, 9.1798),
    ],
]

# =========================
# UTILS
# =========================
def haversine(a, b):
    """Distance in meters between two lat/lon points."""
    lat1, lon1 = a
    lat2, lon2 = b
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    x = math.sin(dlat/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dlon/2)**2
    return 2 * R * math.asin(math.sqrt(x))

def polyline_length(points):
    return sum(haversine(points[i], points[i+1]) for i in range(len(points)-1))

def interpolate_polyline(points, t):
    """Interpolate along polyline with normalized t in [0,1]."""
    total = polyline_length(points)
    target = t * total
    acc = 0.0

    for i in range(len(points)-1):
        seg = haversine(points[i], points[i+1])
        if acc + seg >= target:
            ratio = (target - acc) / seg if seg > 0 else 0
            lat = points[i][0] + ratio * (points[i+1][0] - points[i][0])
            lon = points[i][1] + ratio * (points[i+1][1] - points[i][1])
            return lat, lon
        acc += seg

    return points[-1]

# =========================
# VEHICLES
# =========================
def spawn_vehicles(n):
    vehicles = []
    for i in range(n):
        corridor_id = random.randrange(len(CORRIDORS))
        vehicles.append({
            "vehicle_id": f"V_{i+1:03d}",
            "corridor_id": corridor_id,
            "progress": random.uniform(0.05, 0.9),
            "speed_kmh": random.randint(15, 45)
        })
    return vehicles

def advance(vehicle, dt=1.0):
    points = CORRIDORS[vehicle["corridor_id"]]
    length = polyline_length(points)

    speed_mps = vehicle["speed_kmh"] * 1000 / 3600
    delta = (speed_mps * dt) / max(length, 1.0)
    vehicle["progress"] += delta

    if vehicle["progress"] >= 1.0:
        vehicle["corridor_id"] = random.randrange(len(CORRIDORS))
        vehicle["progress"] = 0.0

def enforce_spacing(vehicles):
    by_corridor = {}
    for v in vehicles:
        by_corridor.setdefault(v["corridor_id"], []).append(v)

    for _, vs in by_corridor.items():
        vs.sort(key=lambda x: x["progress"])

        # congestion-aware spacing
        avg_speed = sum(v["speed_kmh"] for v in vs) / max(len(vs), 1)
        if avg_speed < 15:
            min_gap = BASE_MIN_GAP * 0.5   # jam
        elif avg_speed < 30:
            min_gap = BASE_MIN_GAP
        else:
            min_gap = BASE_MIN_GAP * 1.5   # free flow

        for i in range(1, len(vs)):
            if vs[i]["progress"] - vs[i-1]["progress"] < min_gap:
                vs[i]["progress"] = min(vs[i-1]["progress"] + min_gap, 0.99)

def write_to_redis(vehicle):
    points = CORRIDORS[vehicle["corridor_id"]]
    lat, lon = interpolate_polyline(points, vehicle["progress"])

    r.hset(
        f"vehicle:{vehicle['vehicle_id']}",
        mapping={
            "vehicle_id": vehicle["vehicle_id"],
            "latitude": lat,
            "longitude": lon,
            "speed_kmh": vehicle["speed_kmh"]
        }
    )
    r.expire(f"vehicle:{vehicle['vehicle_id']}", TTL_SECONDS)

# =========================
# MAIN LOOP
# =========================
def main():
    print("Starting corridor-based traffic simulation (no Neo4j)...")
    vehicles = spawn_vehicles(VEHICLE_COUNT)

    while True:
        for v in vehicles:
            advance(v, TICK_SECONDS)

            # small random speed fluctuation
            v["speed_kmh"] = max(5, min(50, v["speed_kmh"] + random.randint(-2, 2)))

        enforce_spacing(vehicles)

        for v in vehicles:
            write_to_redis(v)

        time.sleep(TICK_SECONDS)

if __name__ == "__main__":
    main()
