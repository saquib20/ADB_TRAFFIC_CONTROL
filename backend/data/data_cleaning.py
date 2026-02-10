import xml.etree.ElementTree as ET
import csv
import math

OSM_FILE = "export.osm"
NODE_CSV = "nodes.csv"
ROAD_CSV = "roads.csv"

# -----------------------------
# Haversine distance (meters)
# -----------------------------
def haversine(lat1, lon1, lat2, lon2):
    R = 6371000  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi/2)**2 + \
        math.cos(phi1) * math.cos(phi2) * math.sin(dlambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


# -----------------------------
# Parse OSM XML
# -----------------------------
tree = ET.parse(OSM_FILE)
root = tree.getroot()

nodes = {}
ways = []

# Extract nodes
for node in root.findall("node"):
    node_id = node.attrib["id"]
    lat = float(node.attrib["lat"])
    lon = float(node.attrib["lon"])
    nodes[node_id] = (lat, lon)

# Extract road ways
for way in root.findall("way"):
    tags = {tag.attrib["k"]: tag.attrib["v"] for tag in way.findall("tag")}

    if "highway" not in tags:
        continue  # ignore non-roads

    node_refs = [nd.attrib["ref"] for nd in way.findall("nd")]

    ways.append({
        "id": way.attrib["id"],
        "nodes": node_refs,
        "highway": tags.get("highway"),
        "lanes": tags.get("lanes", "1"),
        "maxspeed": tags.get("maxspeed", "50"),
        "oneway": tags.get("oneway", "false")
    })

# -----------------------------
# Write nodes.csv
# -----------------------------
with open(NODE_CSV, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["node_id", "latitude", "longitude"])

    for node_id, (lat, lon) in nodes.items():
        writer.writerow([node_id, lat, lon])

# -----------------------------
# Write roads.csv
# -----------------------------
with open(ROAD_CSV, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "from_node", "to_node", "road_id",
        "highway", "lanes", "maxspeed",
        "oneway", "distance_m"
    ])

    for way in ways:
        road_id = f"RS_{way['id']}"
        refs = way["nodes"]

        for i in range(len(refs) - 1):
            n1 = refs[i]
            n2 = refs[i + 1]

            if n1 not in nodes or n2 not in nodes:
                continue

            lat1, lon1 = nodes[n1]
            lat2, lon2 = nodes[n2]
            dist = haversine(lat1, lon1, lat2, lon2)

            writer.writerow([
                n1, n2, road_id,
                way["highway"],
                way["lanes"],
                way["maxspeed"],
                way["oneway"],
                round(dist, 2)
            ])
