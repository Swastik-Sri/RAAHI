# Raahi — Smooth Route Finder for Agra

A comfort-first route recommendation system for Agra, India. Instead of optimizing only for shortest distance or speed, Raahi scores road segments for surface damage (potholes and cracks) and recommends smoother routes suited for elderly passengers, pregnant travelers, patient transport, and everyday commuters.

## How It Works
1. **Road Network (`osmnx` + OpenStreetMap):** Downloads Agra's major and connecting drivable road network and caches it in `data/agra_network.graphml`.
2. **Road Damage Scoring (`backend/detector.py` + `ml/train_rdd2022.py`):** Supports YOLOv8 fine-tuned on the RDD2022 India dataset (`D00` Longitudinal Crack, `D10` Transverse Crack, `D20` Alligator Crack, `D40` Pothole) with an OpenCV morphological fallback so photo inspection works out of the box.
3. **Street-Level Scanning (`scripts/scan_mapillary.py`):** Fetches geotagged Mapillary photos in Agra (when `MAPILLARY_ACCESS_TOKEN` is set) and attaches weighted badness scores to matching road segments.
4. **Comfort-Weighted Dijkstra (`backend/routing.py`):** Computes both the standard fastest route (`α = 0`) and the comfort-optimized route using:
   `cost = distance × (1 + α × badness_score)`

## Quick Start

```bash
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:8000` in your browser.

## Optional: Train YOLOv8 on RDD2022 & Scan Live Mapillary Imagery

```bash
# 1. Fine-tune YOLOv8 on RDD2022 India subset
python ml/train_rdd2022.py --data-dir ./datasets/RDD2022_India --epochs 50

# 2. Scan Agra street-level photos from Mapillary
set MAPILLARY_ACCESS_TOKEN=your_token_here
python scripts/scan_mapillary.py --limit 150
```
