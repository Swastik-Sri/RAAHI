"""Agra road-network routing engine implementing comfort-weighted Dijkstra.

Formula from safety_roadmap.pdf:
    cost = distance * (1 + alpha * badness_score)
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import networkx as nx
import osmnx as ox

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
GRAPH_PATH = DATA_DIR / "agra_network.graphml"
DAMAGE_PATH = DATA_DIR / "road_damage.json"

AGRA_LANDMARKS = [
    {"id": "taj_east", "name": "Taj Mahal (East Gate)", "category": "Landmark", "lat": 27.1738, "lon": 78.0496},
    {"id": "agra_cantt", "name": "Agra Cantt Railway Station", "category": "Transit", "lat": 27.1583, "lon": 77.9896},
    {"id": "sn_medical", "name": "SN Medical College & Hospital", "category": "Hospital", "lat": 27.1843, "lon": 78.0135},
    {"id": "sanjay_place", "name": "Sanjay Place", "category": "Commercial", "lat": 27.2007, "lon": 78.0063},
    {"id": "raja_mandi", "name": "Raja Mandi Station", "category": "Transit", "lat": 27.1945, "lon": 77.9970},
    {"id": "isbt", "name": "ISBT Agra (Bus Stand)", "category": "Transit", "lat": 27.2130, "lon": 77.9825},
    {"id": "sikandra", "name": "Sikandra", "category": "Landmark", "lat": 27.2206, "lon": 77.9506},
    {"id": "dayalbagh", "name": "Dayalbagh", "category": "Residential", "lat": 27.2275, "lon": 78.0136},
    {"id": "agra_fort", "name": "Agra Fort", "category": "Landmark", "lat": 27.1795, "lon": 78.0211},
    {"id": "kamla_nagar", "name": "Kamla Nagar", "category": "Residential", "lat": 27.2108, "lon": 78.0273},
    {"id": "fatehabad_rd", "name": "Fatehabad Road (Tajganj)", "category": "Commercial", "lat": 27.1636, "lon": 78.0537},
    {"id": "khandari", "name": "Khandari Crossing", "category": "Junction", "lat": 27.2085, "lon": 77.9958},
]


class RouteEngine:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.graph: nx.MultiDiGraph | None = None
        self.edge_scores: dict[str, float] = {}
        self.markers: list[dict[str, Any]] = []
        self._marker_by_edge: dict[str, dict[str, Any]] = {}

    def ensure_loaded(self) -> None:
        with self._lock:
            if self.graph is not None:
                return
            if not GRAPH_PATH.exists() or not DAMAGE_PATH.exists():
                from scripts.build_agra_graph import build_network_and_damage
                build_network_and_damage()

            self.graph = ox.load_graphml(GRAPH_PATH)
            self._load_damage_data()

    def _load_damage_data(self) -> None:
        if DAMAGE_PATH.exists():
            payload = json.loads(DAMAGE_PATH.read_text(encoding="utf-8"))
            self.edge_scores = {
                str(k): float(v) for k, v in payload.get("edge_scores", {}).items()
            }
            self.markers = list(payload.get("markers", []))
        else:
            self.edge_scores = {}
            self.markers = []

        self._marker_by_edge = {m["edge_key"]: m for m in self.markers if "edge_key" in m}
        self._apply_scores_to_graph()

    def _apply_scores_to_graph(self) -> None:
        assert self.graph is not None
        for u, v, k, data in self.graph.edges(keys=True, data=True):
            edge_key = f"{u}-{v}-{k}"
            badness = self.edge_scores.get(edge_key, 0.0)
            length_m = float(data.get("length", 50.0))
            travel_time_s = float(data.get("travel_time", length_m / 8.0))
            data["badness"] = badness
            data["length_num"] = length_m
            data["travel_time_num"] = travel_time_s

    def _best_edge(self, u: int, v: int, weight_fn) -> tuple[int, dict[str, Any]]:
        assert self.graph is not None
        edge_dict = self.graph.get_edge_data(u, v)
        best_k = None
        best_w = float("inf")
        best_data: dict[str, Any] = {}
        for k, data in edge_dict.items():
            w = weight_fn(data)
            if w < best_w:
                best_w = w
                best_k = k
                best_data = data
        return int(best_k if best_k is not None else 0), best_data

    def _summarize_path(self, node_path: list[int], alpha: float) -> dict[str, Any]:
        assert self.graph is not None
        coords: list[list[float]] = []
        total_length_m = 0.0
        total_time_s = 0.0
        weighted_badness = 0.0
        rough_segments = 0
        potholes = 0
        cracks = 0
        roads: list[str] = []
        marker_ids: list[str] = []

        def cost_fn(d: dict[str, Any]) -> float:
            return d["length_num"] * (1.0 + alpha * d["badness"])

        for i in range(len(node_path) - 1):
            u, v = node_path[i], node_path[i + 1]
            k, data = self._best_edge(u, v, cost_fn)
            edge_key = f"{u}-{v}-{k}"

            length_m = data["length_num"]
            badness = data["badness"]
            # Real-world urban Agra speed adjustment (slightly slower on damaged roads)
            base_time_s = data["travel_time_num"] * 1.35
            if badness >= 1.2:
                base_time_s *= 1.18

            total_length_m += length_m
            total_time_s += base_time_s
            weighted_badness += length_m * badness

            if badness >= 0.85:
                rough_segments += 1
                marker = self._marker_by_edge.get(edge_key)
                if marker:
                    marker_ids.append(marker["id"])
                    potholes += int(marker.get("potholes", 1))
                    cracks += int(marker.get("cracks", 0))
                else:
                    potholes += 1 if badness >= 1.35 else 0
                    cracks += 1

            name = data.get("name")
            if isinstance(name, list):
                name = name[0] if name else ""
            if name:
                name_str = str(name).strip()
                if name_str and (not roads or roads[-1] != name_str):
                    roads.append(name_str)

            geom = data.get("geometry")
            if geom is not None:
                pts = [[round(float(y), 6), round(float(x), 6)] for x, y in geom.coords]
            else:
                pts = [
                    [round(float(self.graph.nodes[u]["y"]), 6), round(float(self.graph.nodes[u]["x"]), 6)],
                    [round(float(self.graph.nodes[v]["y"]), 6), round(float(self.graph.nodes[v]["x"]), 6)],
                ]
            if coords and pts and coords[-1] == pts[0]:
                coords.extend(pts[1:])
            else:
                coords.extend(pts)

        avg_badness = round(weighted_badness / max(1.0, total_length_m), 2)
        if avg_badness < 0.20:
            rating = "Smooth"
        elif avg_badness < 0.45:
            rating = "Mostly Smooth"
        elif avg_badness < 0.85:
            rating = "Moderate Bumps"
        else:
            rating = "Rough"

        return {
            "coordinates": coords,
            "distance_km": round(total_length_m / 1000.0, 2),
            "duration_min": max(1, round(total_time_s / 60.0)),
            "avg_badness": avg_badness,
            "surface_rating": rating,
            "rough_segments": rough_segments,
            "potholes": potholes,
            "cracks": cracks,
            "major_roads": roads[:6],
            "marker_ids": marker_ids,
        }

    def compute_routes(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        alpha: float = 3.0,
    ) -> dict[str, Any]:
        self.ensure_loaded()
        assert self.graph is not None

        with self._lock:
            orig = ox.distance.nearest_nodes(self.graph, start_lon, start_lat)
            dest = ox.distance.nearest_nodes(self.graph, end_lon, end_lat)

            if orig == dest:
                pt = [
                    round(float(self.graph.nodes[orig]["y"]), 6),
                    round(float(self.graph.nodes[orig]["x"]), 6),
                ]
                empty_route = {
                    "coordinates": [pt, pt],
                    "distance_km": 0.0,
                    "duration_min": 0,
                    "avg_badness": 0.0,
                    "surface_rating": "Smooth",
                    "rough_segments": 0,
                    "potholes": 0,
                    "cracks": 0,
                    "major_roads": [],
                    "marker_ids": [],
                }
                return {
                    "fastest": empty_route,
                    "comfort": empty_route,
                    "comparison": {
                        "extra_minutes": 0,
                        "extra_km": 0.0,
                        "rough_segments_avoided": 0,
                        "potholes_avoided": 0,
                        "routes_identical": True,
                    },
                    "alpha": alpha,
                }

            def fastest_weight(u: int, v: int, d: dict[int, dict[str, Any]]) -> float:
                return min(edge["length_num"] for edge in d.values())

            def comfort_weight(u: int, v: int, d: dict[int, dict[str, Any]]) -> float:
                return min(
                    edge["length_num"] * (1.0 + alpha * edge["badness"])
                    for edge in d.values()
                )

            fastest_nodes = nx.shortest_path(self.graph, orig, dest, weight=fastest_weight)
            comfort_nodes = nx.shortest_path(self.graph, orig, dest, weight=comfort_weight)

            fastest_summary = self._summarize_path(fastest_nodes, alpha=0.0)
            comfort_summary = self._summarize_path(comfort_nodes, alpha=alpha)

            identical = fastest_nodes == comfort_nodes
            extra_min = max(0, comfort_summary["duration_min"] - fastest_summary["duration_min"])
            extra_km = round(
                max(0.0, comfort_summary["distance_km"] - fastest_summary["distance_km"]), 2
            )
            avoided_segments = max(
                0, fastest_summary["rough_segments"] - comfort_summary["rough_segments"]
            )
            avoided_potholes = max(
                0, fastest_summary["potholes"] - comfort_summary["potholes"]
            )

            return {
                "fastest": fastest_summary,
                "comfort": comfort_summary,
                "comparison": {
                    "extra_minutes": extra_min,
                    "extra_km": extra_km,
                    "rough_segments_avoided": avoided_segments,
                    "potholes_avoided": avoided_potholes,
                    "routes_identical": identical,
                },
                "alpha": alpha,
            }

    def add_damage_report(
        self,
        lat: float,
        lon: float,
        damage_type: str = "pothole",
        severity: float = 2.0,
        note: str = "",
    ) -> dict[str, Any]:
        """Attach a citizen or camera road-damage report to the nearest Agra road segment."""
        self.ensure_loaded()
        assert self.graph is not None

        with self._lock:
            u, v, k = ox.distance.nearest_edges(self.graph, lon, lat)
            edge_key = f"{u}-{v}-{k}"
            edge_data = self.graph.get_edge_data(u, v, k) or {}
            road_name = edge_data.get("name", "Agra Road")
            if isinstance(road_name, list):
                road_name = road_name[0] if road_name else "Agra Road"

            badness = round(min(3.5, max(0.4, severity)), 2)
            self.edge_scores[edge_key] = max(self.edge_scores.get(edge_key, 0.0), badness)

            # Also update reverse edge if two-way street exists
            if self.graph.has_edge(v, u):
                for rk in self.graph.get_edge_data(v, u).keys():
                    rev_key = f"{v}-{u}-{rk}"
                    self.edge_scores[rev_key] = max(self.edge_scores.get(rev_key, 0.0), badness)

            self._apply_scores_to_graph()

            label_map = {
                "pothole": "Pothole",
                "alligator_crack": "Alligator Crack",
                "transverse_crack": "Transverse Crack",
                "longitudinal_crack": "Longitudinal Crack",
            }
            marker = {
                "id": f"rep-{int(time.time() * 1000)}",
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "edge_key": edge_key,
                "road_name": str(road_name),
                "damage_type": damage_type,
                "label": label_map.get(damage_type, "Road Damage"),
                "badness_score": badness,
                "potholes": 1 if damage_type == "pothole" else 0,
                "cracks": 0 if damage_type == "pothole" else 1,
                "source": "Citizen Report" + (f" ({note})" if note else ""),
            }
            self.markers.insert(0, marker)
            self._marker_by_edge[edge_key] = marker

            # Persist to disk so reports survive restarts
            payload = {
                "source": "agra-updated",
                "edge_scores": self.edge_scores,
                "markers": self.markers,
            }
            DAMAGE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            return marker


engine = RouteEngine()
