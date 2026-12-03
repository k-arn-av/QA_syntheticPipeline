# Ramie Synthetic Drone Dataset & QA Pipeline

A complete Unity/C# synthetic agricultural drone simulation (`Ramie`) paired with a modular, policy-driven Python QA auditor (`syntheticQA`) for validating YOLO object detection datasets before model training.

## Overview

Synthetic data pipelines can silently introduce geometry, coordinate-system, or duplication bugs that degrade object detection models. This repository combines the full simulation and validation workflow:

1. **Unity Drone Simulation (`Ramie/`):** A 3D agricultural environment (`LowPolyFarmLite_Demo`) with an automated drone grid-capture script (`DroneDatasetCapture.cs`) implementing 8-corner 3D-to-2D projection, viewport visibility filtering, edge clamping, and Y-axis alignment.
2. **Automated Python QA Gate (`syntheticQA/`):** Audits image integrity, 1:1 label pairing, YOLO bounding-box geometry, exact/near duplicates, and dataset-level anomalies—outputting a `PASS`, `REVIEW`, or `FAIL` verdict alongside JSON/CSV reports and visual overlays.
3. **Fault-Injection Benchmark (`benchmark_qa.py`):** Validates the auditor itself across 11 defect categories and 5 clean controls before trusting it on generated datasets.

---

## Repository Structure

```text
.
├── Ramie/                                      # Unity 2021.3.8f1 (URP) simulation project
│   ├── Assets/
│   │   ├── DroneDatasetCapture.cs              # Patched drone grid-capture & YOLO export script
│   │   ├── LowPolyFarmLite/Scenes/             # Ramie farm scene (LowPolyFarmLite_Demo)
│   │   └── Snapshots/                          # Generated synthetic datasets (e.g., ramie_dataset_v1)
│   ├── Packages/
│   └── ProjectSettings/
└── syntheticQA/                                # Policy-driven Python QA auditor
    ├── cli.py                                  # Main CLI entry point for running dataset audits
    ├── benchmark_qa.py                         # Fault-injection accuracy benchmark (16 synthetic cases)
    ├── policy.json                             # Configurable QA thresholds & valid class definitions
    ├── requirements.txt                        # Python dependencies
    └── synthetic_qa/
        ├── __init__.py
        ├── checks.py                           # SHA-256, dHash, YOLO box parser, anomaly checks
        ├── models.py                           # Issue and QAPolicy data structures
        └── pipeline.py                         # Core audit orchestration, gate logic, and reporting
