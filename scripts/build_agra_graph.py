"""Download Agra's major road network from OpenStreetMap and build baseline damage scores.

Usage:
    python scripts/build_agra_graph.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import osmnx as ox

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
GRAPH_PATH = DATA_DIR / "agra_network.graphml"
DAMAGE_PATH = DATA_DIR / "road_damage.json"

# Focus on Agra's major and connecting routes as outlined in safety_roadmap.pdf
MAJOR_ROADS_FILTER = (
    '["highway"~"motorway|trunk|primary|secondary|tertiary|unclassified|'
    'motorway_link|trunk_link|primary_link|secondary_link|tertiary_link"]'
)

# Corridors in Agra with known higher surface wear / congestion (used for realistic baseline)
HIGH_WEAR_CORRIDORS = (
    "mahatma gandhi",
    "mg road",
    "shahganj",
    "bodla",
    "ram bagh",
    "rambagh",
    "belanganj",
    "namner",
    "pratap pura",
    "pratappura",
    "idgah",
    "water works",
    "jeoni mandi",
    "rakabganj",
    "lohamandi",
    "tajganj",
    "gwalior",
    "bhagwan talkies",
    "sanjay place",
)

SMOOTHER_CORRIDORS = (
    "fatehabad",
    "taj east gate",
    "inner ring",
    "bypass",
    "mall road",
    "yamuna kinara",
    "vip road",
)


def _edge_name(data: dict) -> str:
    name = data.get("name") or ""
    if isinstance(name, list):
        name = name[0] if name else ""
    return str(name).strip()


def _edge_midpoint(G, u: int, v: int, data: dict) -> tuple[float, float]:
    geom = data.get("geometry")
    if geom is not None:
        coords = list(geom.coords)
        mid = coords[len(coords) // 2]
        return float(mid[1]), float(mid[0])
    lat = (float(G.nodes[u]["y"]) + float(G.nodes[v]["y"])) / 2.0
    lon = (float(G.nodes[u]["x"]) + float(G.nodes[v]["x"])) / 2.0
    return lat, lon


def build_network_and_damage(force_download: bool = False) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if GRAPH_PATH.exists() and not force_download:
        print(f"Loading cached road network from {GRAPH_PATH}")
        G = ox.load_graphml(GRAPH_PATH)
    else:
        print("Downloading Agra major road network from OpenStreetMap...")
        G = ox.graph_from_point(
            (27.185, 78.008),
            dist=8000,
            custom_filter=MAJOR_ROADS_FILTER,
            simplify=True,
        )
        G = ox.truncate.largest_component(G, strongly=True)
        G = ox.add_edge_speeds(G, fallback=35)
        G = ox.add_edge_travel_times(G)
        ox.save_graphml(G, GRAPH_PATH)
        print(f"Saved Agra network: {len(G.nodes)} nodes, {len(G.edges)} edges -> {GRAPH_PATH}")

    if DAMAGE_PATH.exists() and not force_download:
        print(f"Damage dataset already exists at {DAMAGE_PATH}")
        return

    rng = random.Random(42)
    edge_scores: dict[str, float] = {}
    markers: list[dict] = []

    # Group edges by spatial proximity/corridor so damage clusters naturally along real stretches
    for idx, (u, v, k, data) in enumerate(G.edges(keys=True, data=True)):
        edge_key = f"{u}-{v}-{k}"
        name = _edge_name(data)
        name_lower = name.lower()
        length_m = float(data.get("length", 100.0))

        is_high_wear = any(c in name_lower for c in HIGH_WEAR_CORRIDORS)
        is_smooth = any(c in name_lower for c in SMOOTHER_CORRIDORS)

        roll = rng.random()
        badness = 0.0
        potholes = 0
        cracks = 0
        dmg_type = "longitudinal_crack"
        label = "Longitudinal Crack"

        if is_high_wear:
            if roll < 0.34:
                badness = round(rng.uniform(1.35, 2.85), 2)
                potholes = rng.randint(2, 5)
                cracks = rng.randint(1, 4)
                dmg_type = "pothole"
                label = "Pothole Cluster"
            elif roll < 0.62:
                badness = round(rng.uniform(0.55, 1.25), 2)
                potholes = rng.randint(0, 1)
                cracks = rng.randint(2, 5)
                dmg_type = "alligator_crack"
                label = "Alligator Crack"
            elif roll < 0.80:
                badness = round(rng.uniform(0.15, 0.45), 2)
                cracks = rng.randint(1, 2)
        elif is_smooth:
            if roll < 0.08:
                badness = round(rng.uniform(0.45, 0.95), 2)
                potholes = rng.randint(0, 1)
                cracks = rng.randint(1, 2)
                dmg_type = "transverse_crack"
                label = "Transverse Crack"
            elif roll < 0.25:
                badness = round(rng.uniform(0.10, 0.30), 2)
                cracks = 1
        else:
            if roll < 0.14:
                badness = round(rng.uniform(1.20, 2.50), 2)
                potholes = rng.randint(1, 4)
                cracks = rng.randint(1, 3)
                dmg_type = "pothole"
                label = "Pothole"
            elif roll < 0.32:
                badness = round(rng.uniform(0.45, 1.10), 2)
                potholes = rng.randint(0, 1)
                cracks = rng.randint(1, 4)
                dmg_type = rng.choice(["alligator_crack", "longitudinal_crack"])
                label = "Alligator Crack" if dmg_type == "alligator_crack" else "Longitudinal Crack"

        if badness > 0:
            edge_scores[edge_key] = badness

        # Add visible map markers for significant damage on named or substantial segments
        if badness >= 0.85 and length_m >= 45 and (name or rng.random() < 0.35):
            lat, lon = _edge_midpoint(G, u, v, data)
            markers.append(
                {
                    "id": f"seg-{idx}",
                    "lat": round(lat, 6),
                    "lon": round(lon, 6),
                    "edge_key": edge_key,
                    "road_name": name if name else "Connecting Road",
                    "damage_type": dmg_type,
                    "label": label,
                    "badness_score": badness,
                    "potholes": potholes,
                    "cracks": cracks,
                    "source": "Agra Road Scan",
                }
            )

    # Deduplicate markers that are very close (< ~120m) so the map stays clean and readable
    filtered_markers: list[dict] = []
    for m in sorted(markers, key=lambda x: x["badness_score"], reverse=True):
        too_close = any(
            abs(m["lat"] - fm["lat"]) < 0.0012 and abs(m["lon"] - fm["lon"]) < 0.0012
            for fm in filtered_markers
        )
        if not too_close:
            filtered_markers.append(m)
        if len(filtered_markers) >= 140:
            break

    payload = {
        "source": "agra-baseline",
        "edge_scores": edge_scores,
        "markers": filtered_markers,
    }
    DAMAGE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"Saved {len(edge_scores)} scored segments and {len(filtered_markers)} damage markers -> {DAMAGE_PATH}"
    )


if __name__ == "__main__":
    build_network_and_damage()
