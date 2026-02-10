# 🚦 ADB Traffic Control System

ADB Traffic Control is a Smart City Traffic and Vehicle Tracking System developed as part of an Advanced Database (ADB) academic project. The system demonstrates how multiple database technologies can be combined to efficiently handle real-time traffic data, historical storage, and relationship-based analysis.

---

## Project Overview

The system tracks vehicles in real time, visualizes their movement on a map, stores historical traffic data, and enables advanced analysis of relationships between vehicles, roads, and locations.

A polyglot persistence approach is used:
- Redis for real-time vehicle state
- MongoDB for historical and persistent storage
- Neo4j for relationship-based traffic analysis

---

## 2.1 Roles and Responsibilities, Use Case Handled

| Name | Role | Main Responsibilities | Use Case Handled |
|------|------|-----------------------|------------------|
| Veera Venkat Sai | Live Data Producer (Simulation) | Python simulator, GPS generation, TTL state updates, Redis write patterns | UC1: Update Vehicle Position, UC2: Read Live Vehicle State |
| Saquib Khan | Graph Model Owner (Neo4j) | Road network graph model, import intersections and roads, route queries, connectivity | UC3: Compute Best Route, UC4: Find Alternate Path Around Incident |
| Abhilash Anuku | Historical Data Owner (MongoDB) | Trip history schema design, data ingestion, indexing, analytics queries | UC5: Store Trip History, UC6: Retrieve Trip Analytics |
| Jitendra Chittimothu | Congestion Logic Owner (Redis + Neo4j) | Define congestion rules, compute congestion per segment, bridge Redis ↔ Neo4j | UC7: Detect Congestion Hotspots |
| Simranjot Kaur | Monitoring & Alerts Owner (Redis + MongoDB) | Define alert thresholds, trigger alerts, store alert logs | UC8: Generate Alert, UC9: Audit Alerts History |





## System Architecture

Vehicle Simulator / External APIs  
→ Redis (Live Vehicle State)  
→ Backend API  
→ MongoDB (History) + Neo4j (Graph)  
→ React Frontend (Map Visualization)

---

## Key Features

- Live vehicle tracking with frequent updates  
- Interactive map visualization  
- Low-latency data access using Redis  
- Historical trip storage using MongoDB  
- Graph-based traffic relationship analysis with Neo4j  
- Scalable backend API design  

---

## Technology Stack

Backend:
- Python (FastAPI / Flask) or Node.js
- Redis
- MongoDB
- Neo4j

Frontend:
- React.js
- Leaflet.js
- JavaScript and CSS

---

## Project Structure

ADB_TRAFFIC_CONTROL/
- backend/
- frontend/
- data/
- README.md

---

## How to Run the Project

Clone the repository:
```bash
git clone https://github.com/saquib20/ADB_TRAFFIC_CONTROL.git
cd ADB_TRAFFIC_CONTROL

## Start required databases:
Redis (localhost:6379)
MongoDB (localhost:27017)
Neo4j (localhost:7687)


Backend:
cd backend
pip install -r requirements.txt
python server.py
or
node server.js


Frontend:
cd frontend
npm install
npm run dev
Open in browser:
http://localhost:5173



**Example Use Case**
As a traffic control operator, I want to see the most recent position of each vehicle updated every few seconds, so that I can monitor live movement and respond quickly to traffic changes.



Database Responsibilities
Redis:
Stores only the latest vehicle position
Provides very low-latency access
MongoDB:
Stores vehicle trip history
Supports replay and analytics queries
Neo4j:
Stores relationships between vehicles, roads, and locations
Enables traffic pattern and congestion analysis

Sample Queries
# Redis
HGETALL vehicle:V_001
// MongoDB
db.trips.find({ vehicleId: "V_001" }).sort({ ts: -1 })
// Neo4j
MATCH (v:Vehicle)-[:TRAVELS_ON]->(r:Road) RETURN v, r



Academic Context
Course: Advanced Database (ADB)
Focus: Real-time systems and polyglot persistence
Author
Saquib Khan
GitHub: https://github.com/saquib20
License
This project is intended for academic and educational use.

If you want it **shorter**, **more technical**, or **professor-report style**, tell me and I’ll rewrite it in seconds 🚀
