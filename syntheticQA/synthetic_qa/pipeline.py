from __future__ import annotations
import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw

from .checks import (
    check_box_count_anomalies,
    compute_dhash,
    parse_yolo_box,
    pixel_difference,
    sha256_file,
    tiny_image,
)
from .gate import evaluate_gate
from .models import GateResult, Issue, QAPolicy

COLORS = {0: (68, 230, 92), 1: (255, 182, 62)}
CSV_BOX_FIELDS = [
    "image", "line_number", "class_id", "x_center", "y_center",
    "width", "height", "xmin", "ymin", "xmax", "ymax",
    "center_outside", "status", "explanation",
]
CSV_IMAGE_FIELDS = [
    "image", "paired", "readable", "width", "height", "total_rows",
    "in_bounds", "partially_outside", "fully_outside", "other_invalid",
    "invalid_rows", "invalid_pct", "sha256", "dhash_hex", "error",
]


def _write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _order_key(stem: str) -> tuple[int, str]:
    nums = re.findall(r"\d+", stem)
    return (int(nums[-1]) if nums else -1, stem)


def _draw_overlay(src: Path, box_rows: list[dict], dst: Path, mode: str, stats: dict) -> None:
    with Image.open(src) as raw:
        im = raw.convert("RGB")
    w_px, h_px = im.size
    draw = ImageDraw.Draw(im)
    displayed = 0
    for row in box_rows:
        if row["status"] not in {"in_bounds", "partially_outside"}:
            continue
        x, y, w, h = (row[k] for k in ("x_center", "y_center", "width", "height"))
        if mode == "unity_y_flipped":
            y = 1.0 - y
        l = max(0, (x - w / 2) * w_px)
        t = max(0, (y - h / 2) * h_px)
        r = min(w_px - 1, (x + w / 2) * w_px)
        b = min(h_px - 1, (y + h / 2) * h_px)
        if not (l < r and t < b):
            continue
        col = COLORS.get(row["class_id"], (255, 55, 65))
        draw.rectangle((l, t, r, b), outline=col, width=max(2, w_px // 320))
        displayed += 1

    title = f"{mode} | visible {displayed} | fully outside {stats['fully_outside']}"
    draw.rectangle((0, 0, w_px, min(31, h_px)), fill=(15, 21, 28))
    draw.text((5, 7), title, fill=(255, 255, 255))
    im.save(dst, quality=92)


def run_audit(
    source_dir: Path,
    output_dir: Path,
    policy: QAPolicy,
    max_overlays: int = 5,
) -> tuple[dict, GateResult]:
    source = source_dir.expanduser().resolve()
    output = output_dir.expanduser().resolve()

    if not (source / "images").is_dir() or not (source / "labels").is_dir():
        raise ValueError(f"Could not find images/ and labels/ in {source}")
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("Output directory must be outside the source dataset and not contain it")

    output.mkdir(parents=True, exist_ok=True)
    overlay_dir = output / "overlays"
    overlay_dir.mkdir(exist_ok=True)

    images = {
        p.stem: p
        for p in (source / "images").iterdir()
        if p.is_file() and p.suffix.lower() in policy.image_extensions
    }
    labels = {
        p.stem: p
        for p in (source / "labels").iterdir()
        if p.is_file() and p.suffix.lower() == policy.label_extension
    }

    image_only = sorted(set(images) - set(labels))
    label_only = sorted(set(labels) - set(images))

    all_box_rows: list[dict] = []
    image_rows: list[dict] = []
    bboxes_by_stem: dict[str, list[dict]] = {}
    small: dict[str, Image.Image] = {}
    dhashes: dict[str, int] = {}
    hashes_by_stem: dict[str, str] = {}

    sizes: Counter = Counter()
    box_status: Counter = Counter()
    classes_all: Counter = Counter()
    classes_in_bounds: Counter = Counter()

    for stem in sorted(set(images) | set(labels), key=_order_key):
        img_file = images.get(stem)
        lbl_file = labels.get(stem)
        img_name = img_file.name if img_file else f"{stem}{policy.image_extensions[0]}"

        dim_x, dim_y = "", ""
        digest, dh, error = "", "", ""
        readable = False

        if img_file:
            try:
                digest = sha256_file(img_file)
                hashes_by_stem[stem] = digest
                with Image.open(img_file) as im:
                    im.load()
                    dim_x, dim_y = im.size
                    sizes[f"{dim_x}x{dim_y}"] += 1
                    dhashes[stem] = compute_dhash(im)
                    dh = f"{dhashes[stem]:016x}"
                    small[stem] = tiny_image(im)
                readable = True
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"

        boxes: list[dict] = []
        if lbl_file:
            try:
                text = lbl_file.read_text(encoding="utf-8-sig", errors="replace")
                for line_num, line in enumerate(text.splitlines(), 1):
                    if not line.strip():
                        continue
                    row = parse_yolo_box(line, img_name, line_num, policy.classes)
                    boxes.append(row)
                    all_box_rows.append(row)
                    box_status[row["status"]] += 1
                    if isinstance(row["class_id"], int):
                        classes_all[str(row["class_id"])] += 1
                        if row["status"] == "in_bounds":
                            classes_in_bounds[str(row["class_id"])] += 1
            except Exception as exc:
                error += f" | Label read: {exc}"

        bboxes_by_stem[stem] = boxes
        counts = Counter(r["status"] for r in boxes)
        nbad = len(boxes) - counts["in_bounds"]
        image_rows.append(dict(
            image=img_name,
            paired=(img_file is not None and lbl_file is not None),
            readable=readable,
            width=dim_x,
            height=dim_y,
            total_rows=len(boxes),
            in_bounds=counts["in_bounds"],
            partially_outside=counts["partially_outside"],
            fully_outside=counts["fully_outside"],
            other_invalid=nbad - counts["partially_outside"] - counts["fully_outside"],
            invalid_rows=nbad,
            invalid_pct=round(100 * nbad / len(boxes), 2) if boxes else "",
            sha256=digest,
            dhash_hex=dh,
            error=error,
        ))

    # Exact and near-duplicate detection
    in_order = sorted(small, key=_order_key)
    by_digest: dict[str, list[str]] = defaultdict(list)
    for r in image_rows:
        if r["sha256"]:
            by_digest[r["sha256"]].append(r["image"])
    exact_groups = [grp for grp in by_digest.values() if len(grp) > 1]

    candidates: list[dict] = []
    for i, first in enumerate(in_order):
        for second in in_order[i + 1:]:
            hamming = (dhashes[first] ^ dhashes[second]).bit_count()
            if hamming > policy.dhash_max_distance:
                continue
            mae = pixel_difference(small[first], small[second])
            if mae <= policy.pixel_mae_max:
                candidates.append(dict(
                    image_a=images[first].name,
                    image_b=images[second].name,
                    dhash_distance=hamming,
                    mean_abs_pixel_diff_0_to_255=round(mae, 3),
                    is_exact=(hashes_by_stem[first] == hashes_by_stem[second]),
                ))

    pair_rows: list[dict] = []
    for left, right in zip(in_order, in_order[1:]):
        hamming = (dhashes[left] ^ dhashes[right]).bit_count()
        mae = pixel_difference(small[left], small[right])
        pair_rows.append(dict(
            image_a=images[left].name,
            image_b=images[right].name,
            dhash_distance=hamming,
            mean_abs_pixel_diff_0_to_255=round(mae, 3),
            candidate=(hamming <= policy.dhash_max_distance and mae <= policy.pixel_mae_max),
        ))

    # Sample overlays
    by_stem = {Path(r["image"]).stem: r for r in image_rows}
    selectable = [stem for stem in in_order if bboxes_by_stem.get(stem)]
    if selectable and max_overlays > 0:
        worst = max(selectable, key=lambda s: (by_stem[s]["invalid_rows"], by_stem[s]["total_rows"]))
        best = min(selectable, key=lambda s: (by_stem[s]["invalid_rows"], by_stem[s]["total_rows"]))
        chosen: list[str] = []
        for s in [worst, best, selectable[0], selectable[len(selectable) // 2], selectable[-1]]:
            if s not in chosen:
                chosen.append(s)
        for s in selectable:
            if len(chosen) >= max_overlays:
                break
            if s not in chosen:
                chosen.append(s)
        for stem in chosen[:max_overlays]:
            for mode in ("standard_yolo", "unity_y_flipped"):
                _draw_overlay(
                    images[stem], bboxes_by_stem[stem],
                    overlay_dir / f"{stem}_{mode}.jpg", mode, by_stem[stem],
                )

    # Aggregate metrics & evaluate Quality Gate
    total_boxes = len(all_box_rows)
    nvalid = box_status["in_bounds"]
    nbad = total_boxes - nvalid
    empty_labels = sum(1 for r in image_rows if Path(r["image"]).stem in labels and r["total_rows"] == 0)
    empty_pct = round(100 * empty_labels / len(labels), 2) if labels else 0.0

    issues: list[Issue] = check_box_count_anomalies(image_rows, policy)

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(source),
        "images": len(images),
        "label_files": len(labels),
        "paired_images": len(set(images) & set(labels)),
        "images_without_labels": [images[s].name for s in image_only],
        "labels_without_images": [labels[s].name for s in label_only],
        "unreadable_images": [r["image"] for r in image_rows if Path(r["image"]).stem in images and not r["readable"]],
        "dimensions": dict(sizes),
        "annotation_rows": total_boxes,
        "in_bounds": nvalid,
        "invalid_rows": nbad,
        "invalid_percent": round(100 * nbad / total_boxes, 2) if total_boxes else 0.0,
        "empty_label_files": empty_labels,
        "empty_label_percent": empty_pct,
        "status_counts": dict(box_status),
        "all_class_counts": dict(classes_all),
        "in_bounds_class_counts": dict(classes_in_bounds),
        "exact_duplicate_groups": exact_groups,
        "exact_duplicate_group_count": len(exact_groups),
        "all_pairs_near_duplicate_candidate_count": len(candidates),
        "adjacent_pairs": len(pair_rows),
        "adjacent_similarity_candidate_count": sum(r["candidate"] for r in pair_rows),
        "issues": [asdict(i) for i in issues],
    }

    gate = evaluate_gate(summary, issues, policy)
    summary["gate"] = asdict(gate)

    # Write outputs
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _write_csv(output / "per_box.csv", all_box_rows, CSV_BOX_FIELDS)
    _write_csv(output / "per_image.csv", image_rows, CSV_IMAGE_FIELDS)
    _write_csv(output / "adjacent_similarity.csv", pair_rows, ["image_a", "image_b", "dhash_distance", "mean_abs_pixel_diff_0_to_255", "candidate"])
    _write_csv(output / "near_duplicate_candidates.csv", candidates, ["image_a", "image_b", "dhash_distance", "mean_abs_pixel_diff_0_to_255", "is_exact"])

    return summary, gate