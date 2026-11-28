from pathlib import Path
from PIL import Image, ImageDraw
import pytest
from synthetic_qa.models import QAPolicy
from synthetic_qa.pipeline import run_audit


def _default_policy() -> QAPolicy:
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
    im = Image.new("RGB", (128, 128), color=((seed * 53) % 255, (seed * 97) % 255, (seed * 149) % 255))
    draw = ImageDraw.Draw(im)
    draw.rectangle((seed * 10 % 80, seed * 15 % 80, 120, 120), fill=(255, 255, 255))
    im.save(path)


def test_clean_dataset_passes(tmp_path: Path):
    ds = tmp_path / "clean_ds"
    (ds / "images").mkdir(parents=True)
    (ds / "labels").mkdir(parents=True)

    for i in range(3):
        _make_distinct_image(ds / "images" / f"img_{i:03d}.png", seed=i + 1)
        # Vary box counts so identical-count anomaly doesn't trigger
        lines = [f"{i % 2} 0.5 0.5 0.2 0.2" for _ in range(i + 1)]
        (ds / "labels" / f"img_{i:03d}.txt").write_text("\n".join(lines), encoding="utf-8")

    summary, gate = run_audit(ds, tmp_path / "out", _default_policy(), max_overlays=1)
    assert gate.verdict == "PASS"
    assert summary["invalid_rows"] == 0


def test_out_of_bounds_boxes_fail(tmp_path: Path):
    ds = tmp_path / "bad_geom"
    (ds / "images").mkdir(parents=True)
    (ds / "labels").mkdir(parents=True)

    _make_distinct_image(ds / "images" / "img_000.png", seed=1)
    # 1 valid, 1 fully outside, 1 unknown class
    (ds / "labels" / "img_000.txt").write_text(
        "0 0.5 0.5 0.2 0.2\n1 2.5 0.5 0.2 0.2\n9 0.5 0.5 0.1 0.1\n",
        encoding="utf-8",
    )

    summary, gate = run_audit(ds, tmp_path / "out", _default_policy(), max_overlays=0)
    assert gate.verdict == "FAIL"
    assert summary["status_counts"]["fully_outside"] == 1
    assert summary["status_counts"]["unknown_class"] == 1


def test_exact_duplicates_fail(tmp_path: Path):
    ds = tmp_path / "dup_ds"
    (ds / "images").mkdir(parents=True)
    (ds / "labels").mkdir(parents=True)

    _make_distinct_image(ds / "images" / "img_000.png", seed=1)
    _make_distinct_image(ds / "images" / "img_001.png", seed=1)  # exact copy
    for i in range(2):
        (ds / "labels" / f"img_{i:03d}.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    summary, gate = run_audit(ds, tmp_path / "out", _default_policy(), max_overlays=0)
    assert gate.verdict == "FAIL"
    assert summary["exact_duplicate_group_count"] == 1


def test_identical_box_count_triggers_review(tmp_path: Path):
    ds = tmp_path / "anomaly_ds"
    (ds / "images").mkdir(parents=True)
    (ds / "labels").mkdir(parents=True)

    for i in range(3):
        _make_distinct_image(ds / "images" / f"img_{i:03d}.png", seed=i + 10)
        (ds / "labels" / f"img_{i:03d}.txt").write_text("0 0.5 0.5 0.2 0.2\n1 0.3 0.3 0.1 0.1\n", encoding="utf-8")

    summary, gate = run_audit(ds, tmp_path / "out", _default_policy(), max_overlays=0)
    assert gate.verdict == "REVIEW"
    assert any("IDENTICAL_BOX_COUNT_ALL_FRAMES" in t for t in gate.review_triggers)