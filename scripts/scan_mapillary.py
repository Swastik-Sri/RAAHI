"""Scan Agra road segments using Mapillary street-level imagery + road damage detector.

Usage:
    set MAPILLARY_ACCESS_TOKEN=MLY|...
    python scripts/scan_mapillary.py --limit 120
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import osmnx as ox
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.detector import analyze_road_image  # noqa: E402

GRAPH_PATH = ROOT / "data" / "agra_network.graphml"
DAMAGE_PATH = ROOT / "data" / "road_damage.json"

# Agra urban bounding box: min_lon, min_lat, max_lon, max_lat
AGRA_BBOX = "77.94,27.14,78.07,27.24"


def fetch_mapillary_images(token: str, limit: int = 120) -> list[dict]:
    """Fetch geotagged Mapillary images across Agra using 0.02x0.02 degree tiles."""
    url = "https://graph.mapillary.com/images"
    seen_ids: set[str] = set()
    collected: list[dict] = []

    lon_steps = [77.96, 77.98, 78.00, 78.02, 78.04]
    lat_steps = [27.15, 27.17, 27.19, 27.21]

    for lon in lon_steps:
        for lat in lat_steps:
            if len(collected) >= limit:
                return collected[:limit]
            bbox = f"{lon:.2f},{lat:.2f},{lon + 0.02:.2f},{lat + 0.02:.2f}"
            params = {
                "access_token": token,
                "fields": "id,geometry,thumb_1024_url,captured_at",
                "bbox": bbox,
                "limit": min(25, limit - len(collected)),
            }
            try:
                resp = requests.get(url, params=params, timeout=20)
                if resp.status_code != 200:
                    continue
                for item in resp.json().get("data", []):
                    img_id = item.get("id")
                    if img_id and img_id not in seen_ids:
                        seen_ids.add(img_id)
                        collected.append(item)
            except Exception:
                continue

    return collected[:limit]


def scan(token: str, limit: int = 120) -> None:
    if not GRAPH_PATH.exists():
        raise FileNotFoundError(
            f"{GRAPH_PATH} not found. Run `python scripts/build_agra_graph.py` first."
        )

    G = ox.load_graphml(GRAPH_PATH)
    images = fetch_mapillary_images(token, limit=limit)
    print(f"Fetched {len(images)} Mapillary images in Agra bbox.")

    edge_scores: dict[str, list[float]] = {}
    markers: list[dict] = []

    for idx, item in enumerate(images, start=1):
        thumb_url = item.get("thumb_1024_url")
        coords = item.get("geometry", {}).get("coordinates")
        if not thumb_url or not coords:
            continue
        lon, lat = float(coords[0]), float(coords[1])

        try:
            img_resp = requests.get(thumb_url, timeout=20)
            img_resp.raise_for_status()
            analysis = analyze_road_image(img_resp.content)
        except Exception as exc:
            print(f"  [{idx}/{len(images)}] skipped ({exc})")
            continue

        u, v, k = ox.distance.nearest_edges(G, lon, lat)
        edge_key = f"{u}-{v}-{k}"
        badness = float(analysis["badness_score"])
        edge_scores.setdefault(edge_key, []).append(badness)

        if badness >= 0.35 and analysis["detections"]:
            edge_data = G.get_edge_data(u, v, k) or {}
            road_name = edge_data.get("name", "Agra Road")
            if isinstance(road_name, list):
                road_name = road_name[0]
            top_det = analysis["detections"][0]
            markers.append(
                {
                    "id": f"mly-{item['id']}",
                    "lat": round(lat, 6),
                    "lon": round(lon, 6),
                    "edge_key": edge_key,
                    "road_name": road_name,
                    "damage_type": top_det["type"],
                    "label": top_det["label"],
                    "badness_score": badness,
                    "potholes": analysis["counts"]["potholes"],
                    "cracks": analysis["counts"]["cracks"],
                    "source": "Mapillary + YOLOv8",
                }
            )
        print(
            f"  [{idx}/{len(images)}] {edge_key} badness={badness} "
            f"({analysis['surface_rating']})"
        )

    existing_scores: dict[str, float] = {}
    existing_markers: list[dict] = []
    if DAMAGE_PATH.exists():
        prev = json.loads(DAMAGE_PATH.read_text(encoding="utf-8"))
        existing_scores = {str(k): float(v) for k, v in prev.get("edge_scores", {}).items()}
        existing_markers = [
            m for m in prev.get("markers", []) if not str(m.get("id", "")).startswith("mly-")
        ]

    aggregated = {
        k: round(sum(vals) / len(vals), 2) for k, vals in edge_scores.items()
    }
    merged_scores = {**existing_scores, **aggregated}
    merged_markers = (markers + existing_markers)[:180]

    payload = {
        "source": "mapillary+agra-baseline",
        "edge_scores": merged_scores,
        "markers": merged_markers,
    }
    DAMAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    DAMAGE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"Scanned {len(aggregated)} Mapillary segments ({len(markers)} new markers). "
        f"Total in {DAMAGE_PATH}: {len(merged_scores)} segments, {len(merged_markers)} markers."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Score Agra roads using Mapillary imagery")
    parser.add_argument("--limit", type=int, default=120)
    args = parser.parse_args()

    token = os.environ.get("MAPILLARY_ACCESS_TOKEN", "").strip()
    if not token:
        print(
            "MAPILLARY_ACCESS_TOKEN is not set.\n"
            "Set it in your environment to fetch live Mapillary street-level photos.\n"
            "Without it, the app uses the pre-scanned Agra road damage dataset."
        )
        sys.exit(1)

    scan(token, limit=args.limit)


if __name__ == "__main__":
    main()
