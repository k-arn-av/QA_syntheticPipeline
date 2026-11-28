#!/usr/bin/env python3
"""Benchmark suite for synthetic_qa:
1. Fault-injection precision, recall, and false-positive rate across 11 defect categories.
2. Wall-clock runtime and throughput (images/sec, annotations/sec) on a real dataset.

Usage:
  python benchmark_qa.py --dataset "D:\Research\Ramie\Assets\Snapshots\ramie_dataset" --policy policy.json
"""
from __future__ import annotations
import argparse
import tempfile
import time
from pathlib import Path
from PIL import Image, ImageDraw

from synthetic_qa.models import QAPolicy
from synthetic_qa.pipeline import run_audit


def _benchmark_policy() -> QAPolicy:
    return QAPolicy(
        dataset_format="yolo",
        image_extensions=(".png", ".jpg"),
        label_extension=".txt",
        classes={0: "healthy", 1: "diseased"},
        dhash_max_distance=6,
        pixel_mae_max=16.0,
        gate_rules={
            "max_unreadable_images": 0,
            "max_unpaired_files": 0,
            "max_invalid_box_pct": 1.0,
            "max_empty_label_pct": 50.0,
            "max_exact_duplicate_groups": 0,
            "review_near_duplicate_pairs": 1,
            "flag_identical_box_counts_min_images": 3,
        },
    )


def _make_distinct_image(path: Path, seed: int) -> None:
    im = Image.new(
        "RGB",
        (128, 128),
        color=((seed * 53) % 255, (seed * 97) % 255, (seed * 149) % 255),
    )
    draw = ImageDraw.Draw(im)
    x0 = (seed * 17) % 60
    y0 = (seed * 29) % 60
    draw.rectangle((x0, y0, x0 + 50, y0 + 50), fill=(255, 255, 255))
    draw.ellipse((10, 10, 40 + (seed % 30), 40 + (seed % 30)), fill=(20, 20, 20))
    im.save(path)


def _init_ds(base: Path, name: str) -> Path:
    ds = base / name
    (ds / "images").mkdir(parents=True, exist_ok=True)
    (ds / "labels").mkdir(parents=True, exist_ok=True)
    return ds


def run_fault_injection_benchmark() -> dict:
    policy = _benchmark_policy()
    tp = fp = tn = fn = 0
    results: list[tuple[str, str, bool]] = []

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # --- 5 Clean Negative Controls (must PASS with 0 defects) ---
        for idx in range(5):
            ds = _init_ds(root, f"clean_{idx}")
            for i in range(3):
                _make_distinct_image(ds / "images" / f"img_{i:03d}.png", seed=(idx * 10) + i + 1)
                lines = [f"{(i + j) % 2} 0.5 0.5 0.2 0.2" for j in range(i + 1)]
                (ds / "labels" / f"img_{i:03d}.txt").write_text("\n".join(lines), encoding="utf-8")
            _, gate = run_audit(ds, root / f"out_clean_{idx}", policy, max_overlays=0)
            if gate.verdict == "PASS":
                tn += 1
                results.append((f"clean_control_{idx}", "PASS", True))
            else:
                fp += 1
                results.append((f"clean_control_{idx}", gate.verdict, False))

        # --- 11 Fault-Injected Positive Cases (must detect exact defect) ---
        fault_cases = [
            ("fully_outside_box", "0 1.8 0.5 0.2 0.2\n", "FAIL", lambda s, g: s["status_counts"].get("fully_outside", 0) == 1),
            ("partially_outside_box", "0 0.95 0.5 0.2 0.2\n", "FAIL", lambda s, g: s["status_counts"].get("partially_outside", 0) == 1),
            ("malformed_row", "0 0.5 0.5 bad_float\n", "FAIL", lambda s, g: s["status_counts"].get("malformed", 0) == 1),
            ("nonfinite_coord", "0 nan 0.5 0.2 0.2\n", "FAIL", lambda s, g: s["status_counts"].get("nonfinite", 0) == 1),
            ("unknown_class_id", "9 0.5 0.5 0.2 0.2\n", "FAIL", lambda s, g: s["status_counts"].get("unknown_class", 0) == 1),
            ("nonpositive_size", "0 0.5 0.5 0.0 0.2\n", "FAIL", lambda s, g: s["status_counts"].get("nonpositive_size", 0) == 1),
        ]

        for name, bad_line, expected_verdict, check_fn in fault_cases:
            ds = _init_ds(root, name)
            _make_distinct_image(ds / "images" / "img_000.png", seed=1)
            (ds / "labels" / "img_000.txt").write_text(bad_line, encoding="utf-8")
            summary, gate = run_audit(ds, root / f"out_{name}", policy, max_overlays=0)
            ok = (gate.verdict == expected_verdict) and check_fn(summary, gate)
            tp += int(ok)
            fn += int(not ok)
            results.append((name, gate.verdict, ok))

        # 7. Exact duplicate image
        ds = _init_ds(root, "exact_duplicate")
        _make_distinct_image(ds / "images" / "img_000.png", seed=1)
        _make_distinct_image(ds / "images" / "img_001.png", seed=1)
        (ds / "labels" / "img_000.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
        (ds / "labels" / "img_001.txt").write_text("1 0.4 0.4 0.2 0.2\n", encoding="utf-8")
        s, g = run_audit(ds, root / "out_exact_dup", policy, max_overlays=0)
        ok = g.verdict == "FAIL" and s["exact_duplicate_group_count"] == 1
        tp += int(ok); fn += int(not ok)
        results.append(("exact_duplicate", g.verdict, ok))

        # 8. Near-duplicate image (1-pixel tweak)
        ds = _init_ds(root, "near_duplicate")
        p0 = ds / "images" / "img_000.png"
        p1 = ds / "images" / "img_001.png"
        _make_distinct_image(p0, seed=2)
        with Image.open(p0) as im:
            im_copy = im.copy()
            im_copy.putpixel((0, 0), (1, 2, 3))
            im_copy.save(p1)
        (ds / "labels" / "img_000.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
        (ds / "labels" / "img_001.txt").write_text("0 0.5 0.5 0.2 0.2\n1 0.3 0.3 0.1 0.1\n", encoding="utf-8")
        s, g = run_audit(ds, root / "out_near_dup", policy, max_overlays=0)
        ok = g.verdict == "REVIEW" and s["all_pairs_near_duplicate_candidate_count"] >= 1
        tp += int(ok); fn += int(not ok)
        results.append(("near_duplicate", g.verdict, ok))

        # 9. Unpaired image
        ds = _init_ds(root, "unpaired_image")
        _make_distinct_image(ds / "images" / "img_000.png", seed=3)
        s, g = run_audit(ds, root / "out_unpaired", policy, max_overlays=0)
        ok = g.verdict == "FAIL" and len(s["images_without_labels"]) == 1
        tp += int(ok); fn += int(not ok)
        results.append(("unpaired_image", g.verdict, ok))

        # 10. Unreadable / corrupted image
        ds = _init_ds(root, "unreadable_image")
        (ds / "images" / "img_000.png").write_bytes(b"not-a-valid-png-file")
        (ds / "labels" / "img_000.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
        s, g = run_audit(ds, root / "out_unreadable", policy, max_overlays=0)
        ok = g.verdict == "FAIL" and len(s["unreadable_images"]) == 1
        tp += int(ok); fn += int(not ok)
        results.append(("unreadable_image", g.verdict, ok))

        # 11. Identical box-count anomaly across all frames
        ds = _init_ds(root, "identical_box_counts")
        for i in range(3):
            _make_distinct_image(ds / "images" / f"img_{i:03d}.png", seed=i + 20)
            (ds / "labels" / f"img_{i:03d}.txt").write_text("0 0.5 0.5 0.2 0.2\n1 0.3 0.3 0.1 0.1\n", encoding="utf-8")
        s, g = run_audit(ds, root / "out_anomaly", policy, max_overlays=0)
        ok = g.verdict == "REVIEW" and any("IDENTICAL_BOX_COUNT_ALL_FRAMES" in t for t in g.review_triggers)
        tp += int(ok); fn += int(not ok)
        results.append(("identical_box_counts", g.verdict, ok))

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0

    return {
        "total_cases": len(results),
        "fault_categories": tp + fn,
        "clean_controls": tn + fp,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": precision,
        "recall": recall,
        "fpr": fpr,
        "results": results,
    }


def run_throughput_benchmark(dataset: Path, policy_path: Path, runs: int) -> dict:
    policy = QAPolicy.from_json(policy_path)
    times: list[float] = []
    last_summary: dict = {}

    with tempfile.TemporaryDirectory() as tmp:
        for i in range(runs):
            out_dir = Path(tmp) / f"run_{i}"
            t0 = time.perf_counter()
            last_summary, _ = run_audit(dataset, out_dir, policy, max_overlays=5)
            times.append(time.perf_counter() - t0)

    avg_s = sum(times) / len(times)
    images = last_summary["images"]
    boxes = last_summary["annotation_rows"]
    return {
        "runs": runs,
        "avg_seconds": avg_s,
        "min_seconds": min(times),
        "images": images,
        "annotations": boxes,
        "images_per_sec": images / avg_s if avg_s > 0 else 0.0,
        "annotations_per_sec": boxes / avg_s if avg_s > 0 else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark synthetic_qa accuracy and throughput")
    parser.add_argument("--dataset", type=Path, help="Optional dataset path for throughput timing")
    parser.add_argument("--policy", type=Path, default=Path("policy.json"), help="Policy JSON path")
    parser.add_argument("--runs", type=int, default=3, help="Number of timed runs to average (default: 3)")
    args = parser.parse_args()

    print("=== 1. FAULT-INJECTION ACCURACY BENCHMARK ===")
    acc = run_fault_injection_benchmark()
    for name, verdict, passed in acc["results"]:
        status = "OK" if passed else "FAIL"
        print(f"  [{status:4s}] {name:24s} -> {verdict}")

    print(f"\nCases tested      : {acc['total_cases']} ({acc['fault_categories']} fault categories, {acc['clean_controls']} clean controls)")
    print(f"Precision         : {acc['precision']*100:.1f}%  (TP={acc['tp']}, FP={acc['fp']})")
    print(f"Recall            : {acc['recall']*100:.1f}%  (TP={acc['tp']}, FN={acc['fn']})")
    print(f"False Positive Rt : {acc['fpr']*100:.1f}%")

    if args.dataset and args.dataset.exists():
        print("\n=== 2. PIPELINE THROUGHPUT BENCHMARK ===")
        tp_stats = run_throughput_benchmark(args.dataset, args.policy, args.runs)
        print(f"Dataset           : {args.dataset}")
        print(f"Runs averaged     : {tp_stats['runs']}")
        print(f"Avg runtime       : {tp_stats['avg_seconds']:.2f}s (best: {tp_stats['min_seconds']:.2f}s)")
        print(f"Throughput        : {tp_stats['images_per_sec']:.1f} images/sec | {tp_stats['annotations_per_sec']:,.0f} annotations/sec")


if __name__ == "__main__":
    main()