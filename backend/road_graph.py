from neo4j import GraphDatabase

driver = GraphDatabase.driver(
    "bolt://localhost:7687",
    auth=("neo4j", "password")
)

def load_roads():
    roads = {}

    query = """
    MATCH (a:Intersection)-[r:ROAD_TO]->(b:Intersection)
    RETURN r.road_id AS road_id,
           a.node_id AS from_node,
           b.node_id AS to_node,
           a.lat AS lat1, a.lon AS lon1,
           b.lat AS lat2, b.lon AS lon2,
           r.distance_m AS distance
    """

    with driver.session() as s:
        for row in s.run(query):
            roads[row["road_id"]] = {
                "from": row["from_node"],
                "to": row["to_node"],
                "lat1": row["lat1"],
                "lon1": row["lon1"],
                "lat2": row["lat2"],
                "lon2": row["lon2"],
                "distance": row["distance"]
            }

    return roads
