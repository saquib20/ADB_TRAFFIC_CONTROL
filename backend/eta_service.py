import redis
from neo4j import GraphDatabase

# Redis
redis_client = redis.Redis(host="localhost", port=6379, decode_responses=True)

# Neo4j
NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASS = "password"

driver = GraphDatabase.driver(
    NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS)
)

def get_vehicle_speed(vehicle_id):
    key = f"vehicle:{vehicle_id}"
    speed = redis_client.hget(key, "speed_kmh")
    return float(speed) if speed else None

def compute_eta(start_node, end_node, vehicle_id):
    live_speed = get_vehicle_speed(vehicle_id)

    if live_speed is None:
        raise Exception("Vehicle not live")

    query = """
    MATCH (start:Intersection {node_id: $start}),
          (end:Intersection {node_id: $end})
    MATCH p = (start)-[:ROAD_TO*1..50]->(end)
    WITH p,
         reduce(
           time = 0.0,
           r IN relationships(p) |
           time + (r.distance_m /
                   (min($speed, r.maxspeed) * 1000.0 / 3600.0))
         ) AS total_time
    RETURN total_time
    ORDER BY total_time
    LIMIT 1
    """

    with driver.session() as session:
        result = session.run(
            query,
            start=start_node,
            end=end_node,
            speed=live_speed
        )
        record = result.single()
        return record["total_time"]

# Example usage
eta = compute_eta(
    start_node="434201",
    end_node="1478323292",
    vehicle_id="V_012"
)

print(f"ETA (seconds): {eta:.2f}")
