"""FastAPI application for Raahi — Agra Comfort-First Route Finder."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.detector import analyze_road_image
from backend.routing import AGRA_LANDMARKS, engine

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT / "frontend" / "dist"

app = FastAPI(
    title="Raahi — Safety-First Route Recommendation",
    description="Comfort-optimized routing for Agra using road surface quality scoring.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RouteRequest(BaseModel):
    start_lat: float = Field(..., ge=27.05, le=27.35)
    start_lon: float = Field(..., ge=77.85, le=78.20)
    end_lat: float = Field(..., ge=27.05, le=27.35)
    end_lon: float = Field(..., ge=77.85, le=78.20)
    alpha: float = Field(3.0, ge=0.0, le=10.0)


class ReportRequest(BaseModel):
    lat: float = Field(..., ge=27.05, le=27.35)
    lon: float = Field(..., ge=77.85, le=78.20)
    damage_type: str = Field("pothole")
    severity: float = Field(2.0, ge=0.4, le=3.5)
    note: Optional[str] = ""


@app.on_event("startup")
def startup_load() -> None:
    engine.ensure_loaded()


@app.get("/api/health")
def health():
    engine.ensure_loaded()
    return {
        "status": "ok",
        "nodes": len(engine.graph.nodes) if engine.graph else 0,
        "edges": len(engine.graph.edges) if engine.graph else 0,
        "markers": len(engine.markers),
    }


@app.get("/api/landmarks")
def get_landmarks():
    return {"landmarks": AGRA_LANDMARKS}


@app.get("/api/damage-markers")
def get_damage_markers():
    engine.ensure_loaded()
    return {"markers": engine.markers}


@app.post("/api/route")
def calculate_route(req: RouteRequest):
    try:
        return engine.compute_routes(
            start_lat=req.start_lat,
            start_lon=req.start_lon,
            end_lat=req.end_lat,
            end_lon=req.end_lon,
            alpha=req.alpha,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not compute route: {exc}") from exc


@app.post("/api/inspect-photo")
async def inspect_photo(file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty image file")
    try:
        return analyze_road_image(data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not process image: {exc}") from exc


@app.post("/api/report-damage")
def report_damage(req: ReportRequest):
    marker = engine.add_damage_report(
        lat=req.lat,
        lon=req.lon,
        damage_type=req.damage_type,
        severity=req.severity,
        note=(req.note or "").strip(),
    )
    return {"marker": marker}


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
