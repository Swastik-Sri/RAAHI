"""Single-command launcher for Raahi — Safety-First Route Recommendation System."""

from pathlib import Path
import uvicorn

from scripts.build_agra_graph import build_network_and_damage

ROOT = Path(__file__).resolve().parent


def main() -> None:
    if not (ROOT / "data" / "agra_network.graphml").exists():
        build_network_and_damage()

    print("Starting Raahi at http://0.0.0.0:8000")
    uvicorn.run("backend.app:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
