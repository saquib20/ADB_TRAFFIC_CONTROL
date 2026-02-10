import mongoose from "mongoose";

const PointSchema = new mongoose.Schema(
  {
    ts: { type: Date, required: true },
    lat: { type: Number, required: true },
    lon: { type: Number, required: true },
    speedKmh: { type: Number, default: 0 },
    roadId: { type: String, default: "" },
  },
  { _id: false }
);

const TripSchema = new mongoose.Schema(
  {
    vehicleId: { type: String, required: true, index: true },
    mode: { type: String, default: "car" }, // car/bus/bike etc.
    routeId: { type: String, required: true },
    startedAt: { type: Date, required: true },
    endedAt: { type: Date, required: true },
    start: { lat: Number, lon: Number },
    end: { lat: Number, lon: Number },
    distanceKm: { type: Number, default: 0 },
    durationSec: { type: Number, default: 0 },
    points: { type: [PointSchema], default: [] },
  },
  { timestamps: true }
);

export default mongoose.model("Trip", TripSchema);
