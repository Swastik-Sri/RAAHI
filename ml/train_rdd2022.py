"""Fine-tune YOLOv8 on the RDD2022 India road-damage dataset.

Classes in RDD2022:
    0: D00 - Longitudinal Crack
    1: D10 - Transverse Crack
    2: D20 - Alligator Crack
    3: D40 - Pothole

Usage:
    python ml/train_rdd2022.py --data-dir ./datasets/RDD2022_India --epochs 50 --batch 16
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ultralytics import YOLO


RDD_CLASSES = {
    0: "Longitudinal Crack (D00)",
    1: "Transverse Crack (D10)",
    2: "Alligator Crack (D20)",
    3: "Pothole (D40)",
}


def write_dataset_yaml(data_dir: Path, output_yaml: Path) -> Path:
    """Create a Ultralytics YOLO dataset config pointing to the RDD2022 India split."""
    yaml_text = (
        f"path: {data_dir.resolve().as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/test\n\n"
        "names:\n"
        "  0: longitudinal_crack\n"
        "  1: transverse_crack\n"
        "  2: alligator_crack\n"
        "  3: pothole\n"
    )
    output_yaml.parent.mkdir(parents=True, exist_ok=True)
    output_yaml.write_text(yaml_text, encoding="utf-8")
    return output_yaml


def train(
    data_dir: Path,
    base_model: str = "yolov8n.pt",
    epochs: int = 50,
    imgsz: int = 640,
    batch: int = 16,
    output_weights: Path = Path("models/rdd2022_yolov8.pt"),
) -> Path:
    """Train YOLOv8 on RDD2022 and copy best weights to output_weights."""
    yaml_path = write_dataset_yaml(data_dir, Path("ml/rdd2022_india.yaml"))
    model = YOLO(base_model)
    results = model.train(
        data=str(yaml_path),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project="runs/rdd2022",
        name="yolov8_india",
        exist_ok=True,
    )

    best_pt = Path(results.save_dir) / "weights" / "best.pt"
    if best_pt.exists():
        output_weights.parent.mkdir(parents=True, exist_ok=True)
        output_weights.write_bytes(best_pt.read_bytes())
        print(f"Saved fine-tuned weights to {output_weights}")
    return output_weights


def main() -> None:
    parser = argparse.ArgumentParser(description="Train YOLOv8 on RDD2022 India subset")
    parser.add_argument("--data-dir", type=Path, default=Path("datasets/RDD2022_India"))
    parser.add_argument("--base-model", type=str, default="yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--out", type=Path, default=Path("models/rdd2022_yolov8.pt"))
    args = parser.parse_args()

    if not args.data_dir.exists():
        raise FileNotFoundError(
            f"Dataset directory not found: {args.data_dir}\n"
            "Download the RDD2022 India subset (CRDDC 2022) and convert XML/VOC annotations "
            "to YOLO format under images/{train,val} and labels/{train,val}."
        )

    train(
        data_dir=args.data_dir,
        base_model=args.base_model,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        output_weights=args.out,
    )


if __name__ == "__main__":
    main()
