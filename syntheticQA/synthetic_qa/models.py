from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import json


@dataclass
class QAPolicy:
    dataset_format: str
    image_extensions: tuple[str, ...]
    label_extension: str
    classes: dict[int, str]
    dhash_max_distance: int
    pixel_mae_max: float
    gate_rules: dict[str, Any]

    @classmethod
    def from_json(cls, path: Path) -> QAPolicy:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            dataset_format=raw.get("dataset_format", "yolo"),
            image_extensions=tuple(ext.lower() for ext in raw.get("image_extensions", [".png"])),
            label_extension=raw.get("label_extension", ".txt").lower(),
            classes={int(k): v for k, v in raw["classes"].items()},
            dhash_max_distance=int(raw["similarity"]["dhash_max_distance"]),
            pixel_mae_max=float(raw["similarity"]["pixel_mae_max"]),
            gate_rules=raw["gate_rules"],
        )


@dataclass
class Issue:
    code: str            # e.g., "BOX_FULLY_OUTSIDE", "IDENTICAL_COUNT_ANOMALY"
    severity: str        # "ERROR" | "WARNING"
    message: str
    location: str = ""   # filename or "dataset"
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class GateResult:
    verdict: str         # "PASS" | "REVIEW" | "FAIL"
    failed_rules: list[str]
    review_triggers: list[str]