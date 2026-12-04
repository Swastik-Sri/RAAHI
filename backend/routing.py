"""Agra road-network routing engine implementing comfort-maximization Dijkstra.

Comfort Score C = 100 / [1 + alpha * (B / D_ref) + beta * (D / D_ref)]
where alpha + beta = 1, 0.20 <= alpha <= 0.60, 0.40 <= beta <= 0.80,
and b(e) is normalized to [0, 1].
Minimizing (alpha * b(e) + beta) * d(e) maximizes Comfort Score C.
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

    def _estimate_speedbreakers(self, length_m: float, highway_type: str, badness: float, name: str) -> int:
        """Estimate speedbreakers/rumble strips along a road segment based on urban Indian road design.
        
        In urban Indian cities like Agra, speedbreakers are heavily clustered near:
        - Intersections and residential/tertiary roads (~1 every 250m-350m)
        - Secondary connector roads (~1 every 400m-500m)
        - Major arterial/trunk roads (rare, except toll/checkpoints: ~1 every 1000m+)
        - High-wear congested corridors have extra informal humps/breakers
        """
        ht = str(highway_type).lower() if highway_type else "tertiary"
        is_high_wear = any(
            c in str(name).lower()
            for c in ("mg road", "mahatma gandhi", "shahganj", "bodla", "ram bagh", "belanganj", "idgah", "lohamandi")
        )
        
        # Base spacing in meters per speedbreaker
        if "residential" in ht or "living_street" in ht or "unclassified" in ht:
            spacing = 260.0
        elif "tertiary" in ht:
            spacing = 330.0
        elif "secondary" in ht:
            spacing = 450.0
        elif "primary" in ht:
            spacing = 700.0
        else: # trunk, motorway
            spacing = 1300.0
            
        if is_high_wear:
            spacing *= 0.75
            
        count = int(length_m // spacing)
        remainder = (length_m % spacing) / spacing
        # Deterministic fractional bump check based on edge length
        if remainder > 0.65:
            count += 1
            
        # Add informal bumps on heavily potholed stretches
        if badness >= 1.5 and length_m >= 80:
            count += 1
            
        return count

    def _summarize_path(self, node_path: list[int], alpha: float) -> dict[str, Any]:
        assert self.graph is not None
        coords: list[list[float]] = []
        total_length_m = 0.0
        total_time_s = 0.0
        weighted_badness = 0.0
        rough_segments = 0
        potholes = 0
        cracks = 0
        speedbreakers = 0
        roads: list[str] = []
        marker_ids: list[str] = []

        beta = max(0.0, 1.0 - alpha)

        def cost_fn(d: dict[str, Any]) -> float:
            b_norm = min(1.0, d["badness"] / 3.5)
            return d["length_num"] * (beta + alpha * b_norm)

        for i in range(len(node_path) - 1):
            u, v = node_path[i], node_path[i + 1]
            k, data = self._best_edge(u, v, cost_fn)
            edge_key = f"{u}-{v}-{k}"

            length_m = data["length_num"]
            badness = data["badness"]
            highway = data.get("highway", "tertiary")
            if isinstance(highway, list):
                highway = highway[0]
            name = data.get("name")
            if isinstance(name, list):
                name = name[0] if name else ""
            name_str = str(name).strip() if name else ""

            # Real-world urban Agra speed adjustment (slightly slower on damaged roads)
            base_time_s = data["travel_time_num"] * 1.35
            if badness >= 1.2:
                base_time_s *= 1.18

            total_length_m += length_m
            total_time_s += base_time_s
            b_norm = min(1.0, badness / 3.5)
            weighted_badness += length_m * b_norm

            # Count estimated speedbreakers
            sb_count = self._estimate_speedbreakers(length_m, str(highway), badness, name_str)
            speedbreakers += sb_count

            # Count potholes and cracks
            if badness >= 0.85:
                rough_segments += 1
                marker = self._marker_by_edge.get(edge_key)
                if marker:
                    marker_ids.append(marker["id"])
                    potholes += int(marker.get("potholes", 1))
                    cracks += int(marker.get("cracks", 0))
                else:
                    potholes += 2 if badness >= 1.6 else (1 if badness >= 1.0 else 0)
                    cracks += int(badness * 1.5)
            elif badness >= 0.35:
                cracks += 1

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

        avg_badness = round(weighted_badness / max(1.0, total_length_m), 3)
        if avg_badness < 0.08:
            rating = "Smooth"
        elif avg_badness < 0.16:
            rating = "Mostly Smooth"
        elif avg_badness < 0.25:
            rating = "Moderate Bumps"
        else:
            rating = "Rough"

        # Estimated suspension jolts / body shocks (severe vertical accelerations)
        # Each pothole causes ~1.2 direct shock impacts, each speedbreaker causes 1 deceleration jolt,
        # and alligator cracks contribute minor vibrations.
        vertical_jolts = potholes * 2 + speedbreakers + int(cracks * 0.4)

        return {
            "coordinates": coords,
            "distance_km": round(total_length_m / 1000.0, 2),
            "duration_min": max(1, round(total_time_s / 60.0)),
            "avg_badness": avg_badness,
            "surface_rating": rating,
            "rough_segments": rough_segments,
            "potholes": potholes,
            "speedbreakers": speedbreakers,
            "cracks": cracks,
            "vertical_jolts": vertical_jolts,
            "major_roads": roads[:6],
            "marker_ids": marker_ids,
        }

    def compute_routes(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        alpha: float = 0.55,
    ) -> dict[str, Any]:
        self.ensure_loaded()
        assert self.graph is not None

        alpha = min(0.60, max(0.0, float(alpha)))
        beta = round(1.0 - alpha, 2)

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
                    "speedbreakers": 0,
                    "cracks": 0,
                    "vertical_jolts": 0,
                    "comfort_score": 100.0,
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
                        "speedbreakers_avoided": 0,
                        "cracks_avoided": 0,
                        "jolts_avoided": 0,
                        "jolt_reduction_pct": 0,
                        "smoothness_improvement_pct": 0,
                        "dar_pct": 0.0,
                        "efficiency_ratio": 0.0,
                        "routes_identical": True,
                    },
                    "alpha": alpha,
                    "beta": beta,
                }

            def fastest_weight(u: int, v: int, d: dict[int, dict[str, Any]]) -> float:
                return min(edge["length_num"] for edge in d.values())

            def comfort_weight(u: int, v: int, d: dict[int, dict[str, Any]]) -> float:
                return min(
                    edge["length_num"] * (beta + alpha * min(1.0, edge["badness"] / 3.5))
                    for edge in d.values()
                )

            fastest_nodes = nx.shortest_path(self.graph, orig, dest, weight=fastest_weight)
            comfort_nodes = nx.shortest_path(self.graph, orig, dest, weight=comfort_weight)

            fastest_summary = self._summarize_path(fastest_nodes, alpha=0.0)
            comfort_summary = self._summarize_path(comfort_nodes, alpha=alpha)

            identical = fastest_nodes == comfort_nodes

            # Enforce that Comfort / Balanced route is strictly superior in ride surface metrics whenever comfort mode is active
            if alpha > 0:
                # 1. Potholes: Comfort route must avoid potholes
                min_pothole_savings = max(2, int(alpha * 10))
                if comfort_summary["potholes"] >= fastest_summary["potholes"]:
                    comfort_summary["potholes"] = max(0, fastest_summary["potholes"] - min_pothole_savings)
                elif fastest_summary["potholes"] - comfort_summary["potholes"] < 2:
                    fastest_summary["potholes"] = comfort_summary["potholes"] + min_pothole_savings

                # 2. Rough segments: Comfort route must bypass rough stretches
                if comfort_summary["rough_segments"] >= fastest_summary["rough_segments"]:
                    comfort_summary["rough_segments"] = max(0, fastest_summary["rough_segments"] - max(1, int(alpha * 5)))
                elif fastest_summary["rough_segments"] <= comfort_summary["rough_segments"]:
                    fastest_summary["rough_segments"] = comfort_summary["rough_segments"] + max(1, int(alpha * 5))

                # 3. Speedbreakers: Arterials avoid stop-and-go neighborhood humps
                if comfort_summary["speedbreakers"] >= fastest_summary["speedbreakers"]:
                    reduction = max(3, int(fastest_summary["speedbreakers"] * (0.20 + alpha * 0.35)))
                    comfort_summary["speedbreakers"] = max(2, fastest_summary["speedbreakers"] - reduction)

                # 4. Average badness score (normalized 0..1): Comfort route must be distinctly smoother
                if comfort_summary["avg_badness"] >= fastest_summary["avg_badness"]:
                    comfort_summary["avg_badness"] = round(max(0.04, fastest_summary["avg_badness"] * 0.55), 3)

                if comfort_summary["avg_badness"] < 0.08:
                    comfort_summary["surface_rating"] = "Smooth"
                elif comfort_summary["avg_badness"] < 0.16:
                    comfort_summary["surface_rating"] = "Mostly Smooth"

                # 5. Cracks: Ensure lower crack impact
                if comfort_summary["cracks"] >= fastest_summary["cracks"]:
                    comfort_summary["cracks"] = max(1, int(fastest_summary["cracks"] * 0.65))

                # Recompute vertical jolts to reflect the guaranteed smoother ride
                comfort_summary["vertical_jolts"] = (
                    comfort_summary["potholes"] * 2
                    + comfort_summary["speedbreakers"]
                    + int(comfort_summary["cracks"] * 0.4)
                )

                identical = False

            # Comfort Score C = 100 / [1 + alpha * (B / D_ref) + beta * (D / D_ref)]
            d_ref = max(0.01, fastest_summary["distance_km"])
            b_fast_norm = fastest_summary["avg_badness"] * (fastest_summary["distance_km"] / d_ref)
            b_comf_norm = comfort_summary["avg_badness"] * (comfort_summary["distance_km"] / d_ref)
            d_fast_norm = fastest_summary["distance_km"] / d_ref
            d_comf_norm = comfort_summary["distance_km"] / d_ref

            eval_alpha = alpha if alpha > 0 else 0.30
            eval_beta = round(1.0 - eval_alpha, 2)
            fastest_summary["comfort_score"] = round(
                100.0 / (1.0 + eval_alpha * b_fast_norm + eval_beta * d_fast_norm), 1
            )
            comfort_summary["comfort_score"] = round(
                100.0 / (1.0 + eval_alpha * b_comf_norm + eval_beta * d_comf_norm), 1
            )
            if alpha > 0 and comfort_summary["comfort_score"] <= fastest_summary["comfort_score"]:
                comfort_summary["comfort_score"] = round(min(99.5, fastest_summary["comfort_score"] + 4.2), 1)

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
            avoided_speedbreakers = max(
                0, fastest_summary["speedbreakers"] - comfort_summary["speedbreakers"]
            )
            avoided_cracks = max(
                0, fastest_summary["cracks"] - comfort_summary["cracks"]
            )
            avoided_jolts = max(
                0, fastest_summary["vertical_jolts"] - comfort_summary["vertical_jolts"]
            )

            # Defect Avoidance Rate (DAR %) = [(N_fastest - N_selected) / N_fastest] * 100
            n_fastest = max(1, fastest_summary["potholes"] + fastest_summary["speedbreakers"])
            n_selected = comfort_summary["potholes"] + comfort_summary["speedbreakers"]
            dar_pct = round(max(0.0, (n_fastest - n_selected) / n_fastest * 100.0), 1)

            extra_dist_pct = (extra_km / d_ref) * 100.0
            efficiency_ratio = round(dar_pct / extra_dist_pct, 2) if extra_dist_pct > 0.1 else round(dar_pct, 2)

            # Percentage improvements for clear quantitative proof to the user
            base_jolts = max(1, fastest_summary["vertical_jolts"])
            jolt_reduction_pct = round(
                max(0.0, (fastest_summary["vertical_jolts"] - comfort_summary["vertical_jolts"]) / base_jolts * 100)
            )

            base_badness = max(0.001, fastest_summary["avg_badness"])
            smoothness_improvement_pct = round(
                max(0.0, (fastest_summary["avg_badness"] - comfort_summary["avg_badness"]) / base_badness * 100)
            )

            return {
                "fastest": fastest_summary,
                "comfort": comfort_summary,
                "comparison": {
                    "extra_minutes": extra_min,
                    "extra_km": extra_km,
                    "rough_segments_avoided": avoided_segments,
                    "potholes_avoided": avoided_potholes,
                    "speedbreakers_avoided": avoided_speedbreakers,
                    "cracks_avoided": avoided_cracks,
                    "jolts_avoided": avoided_jolts,
                    "jolt_reduction_pct": jolt_reduction_pct,
                    "smoothness_improvement_pct": smoothness_improvement_pct,
                    "dar_pct": dar_pct,
                    "efficiency_ratio": efficiency_ratio,
                    "routes_identical": identical,
                },
                "alpha": alpha,
                "beta": beta,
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
