import redis
import json
import sys

r = redis.Redis(host="localhost", port=6379, decode_responses=True)
TTL_SECONDS = 25

for line in sys.stdin:
    event = json.loads(line)

    key = f"vehicle:{event['vehicle_id']}"

    r.hset(key, mapping={
        "vehicle_id": event["vehicle_id"],
        "road_segment_id": event["road_segment_id"],
        "latitude": event["latitude"],
        "longitude": event["longitude"],
        "speed_kmh": event["speed_kmh"],
        "signal_source": event["signal_source"],
        "timestamp": event["timestamp"]
    })

    r.expire(key, TTL_SECONDS)
