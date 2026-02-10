from neo4j import GraphDatabase

driver = GraphDatabase.driver(
    "bolt://127.0.0.1:7687",
    auth=("neo4j", "YOUR_REAL_PASSWORD")
)

with driver.session() as session:
    session.run("RETURN 1")

print("Neo4j auth from Python: OK")
