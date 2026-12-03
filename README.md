# Ramie Synthetic Drone Dataset & QA Pipeline

A complete Unity/C# synthetic agricultural drone simulation (`Ramie`) paired with a modular, policy-driven Python QA auditor (`syntheticQA`) for validating YOLO object detection datasets before model training.

## Overview

Synthetic data pipelines can silently introduce geometry, coordinate-system, or duplication bugs that degrade object detection models. This repository combines the full simulation and validation workflow:

1. **Unity Drone Simulation (`Ramie/`):** A 3D agricultural environment (`LowPolyFarmLite_Demo`) with an automated drone grid-capture script (`DroneDatasetCapture.cs`) implementing 8-corner 3D-to-2D projection, viewport visibility filtering, edge clamping, and Y-axis alignment.
2. **Automated Python QA Gate (`syntheticQA/`):** Audits image integrity, 1:1 label pairing, YOLO bounding-box geometry, exact/near duplicates, and dataset-level anomalies—outputting a `PASS`, `REVIEW`, or `FAIL` verdict alongside JSON/CSV reports and visual overlays.
3. **Fault-Injection Benchmark (`benchmark_qa.py`):** Validates the auditor itself across 11 defect categories and 5 clean controls before trusting it on generated datasets.

---


## Key Features

* **Unity/C# Capture Pipeline (`DroneDatasetCapture.cs`):**
  * **8-Corner 3D-to-2D Projection:** Projects all 8 corners of each plant's 3D bounding box into camera viewport space rather than relying on center-point approximations.
  * **Viewport Visibility Filtering:** Culls objects behind the camera or outside the `[0, 1]` viewport before exporting labels.
  * **Edge Clamping & Y-Axis Alignment:** Clamps partially visible edge boxes to the frame and converts Unity's bottom-left viewport origin to YOLO's top-left coordinate system.
* **Policy-Driven QA Gates (`policy.json`):** Configure valid class IDs, maximum invalid-box thresholds, duplicate sensitivity, and gate rules without modifying code.
* **YOLO Geometry Validation:** Detects malformed rows, `NaN`/infinite values, unknown class IDs, non-positive dimensions, and out-of-bounds boxes (`fully_outside`, `partially_outside`, `in_bounds`) with an `EPS = 1e-5` tolerance for 6-decimal (`F6`) floating-point serialization rounding.
* **Exact & Near-Duplicate Detection:** Combines **SHA-256** hashing for byte-identical frames with **64-bit dHash** perceptual hashing and RGB pixel-difference checks to flag overlapping drone grid captures.
* **Automated Reporting:** Generates `summary.json`, per-frame/per-box CSV logs, and `*_standard_yolo.jpg` visual overlays for rapid spot-checking.

---

## Quickstart

### 1. Generate Synthetic Data (Unity)
1. Open the `Ramie/` folder in **Unity 2021.3.8f1** (URP, DX11).
2. Load `Assets/LowPolyFarmLite/Scenes/LowPolyFarmLite_Demo`.
3. Select `drone orange Variant` in the Hierarchy, verify `Image Width` / `Image Height` (`2048`) and `Dataset Folder Name` (e.g., `ramie_dataset_v1`) on **Drone Dataset Capture (Script)**, and press **Play**.
4. Wait for `Capture complete` in the Unity Console; images and YOLO labels are written to `Ramie/Assets/Snapshots/<datasetFolderName>/`.

### 2. Setup Python QA Environment
```bash
cd syntheticQA
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Run the Fault-Injection Benchmark
Verify that all 11 defect detectors and 5 clean controls pass before auditing real data:
```bash
python benchmark_qa.py
```

### 4. Audit the Generated Dataset
```bash
python cli.py \
  --dataset "../Ramie/Assets/Snapshots/ramie_dataset_v1" \
  --out "../Ramie_QA_Reports/V1_patched" \
  --policy policy.json
```

---

## Validation Results

### 1. Auditor Accuracy (`benchmark_qa.py`)
* **Test Cases:** 16 (11 defect categories + 5 clean controls)
* **Precision:** 100.0% (`TP=11, FP=0`)
* **Recall:** 100.0% (`TP=11, FN=0`)
* **False Positive Rate:** 0.0%

### 2. Case Study: Ramie Dataset V0 (Baseline) vs. V1 (Patched)
Audited 96 high-resolution (`2048×2048`) simulated drone frames in **3.85s** (**5,651 annotations/sec** on V0):

| Metric | V0 (Baseline) | V1 (Patched) | Impact |
| :--- | :--- | :--- | :--- |
| **QA Gate Verdict** | `FAIL` | `REVIEW` | Eliminated all hard-fail triggers |
| **Paired Images** | 96 / 96 | 96 / 96 | 100% pairing maintained |
| **Total Annotations** | 21,757 | 228 | Removed 21,529 off-screen ghost boxes |
| **Invalid Box Rate** | **99.6%** | **0.0%** | **-99.6 pp** (100% geometrically valid) |
| **Exact Duplicates** | 0 | 0 | Clean |
| **Near-Duplicate Pairs** | — | 7 | Flagged for manual review (grid overlap) |

> **Why V1 is `REVIEW`:** All critical geometry defects were eliminated (`0.0%` invalid boxes). The auditor intentionally flags 7 near-duplicate frame pairs caused by overlapping drone flight paths so downstream ML workflows can apply group-aware train/val splitting and prevent data leakage.

---

## Tech Stack

* **Simulation & Data Generation:** Unity 2021.3.8f1 (URP), C#
* **QA Pipeline:** Python, Pillow (`PIL`), JSON, `pytest`

---

## `.gitignore` Recommendations
Ensure your root `.gitignore` excludes auto-generated and heavy directories before pushing:
* `Ramie/Library/`, `Ramie/Temp/`, `Ramie/Logs/`, `Ramie/Obj/`
* `syntheticQA/.venv/`, `__pycache__/`
* Raw high-res image exports (`Ramie/Assets/Snapshots/*/images/*.png`) if hosting datasets externally.
