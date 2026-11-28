from __future__ import annotations
import hashlib
import math
from collections import Counter
from pathlib import Path
from PIL import Image, ImageChops, ImageStat
from .models import Issue, QAPolicy


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_dhash(image: Image.Image) -> int:
    im = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    vals = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
    n = 0
    for row in range(8):
        for col in range(8):
            n = (n << 1) | (vals[row * 9 + col] > vals[row * 9 + col + 1])
    return n


def tiny_image(image: Image.Image) -> Image.Image:
    return image.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)


def pixel_difference(left: Image.Image, right: Image.Image) -> float:
    return sum(ImageStat.Stat(ImageChops.difference(left, right)).mean) / 3.0


def parse_yolo_box(text: str, image_name: str, line_no: int, valid_classes: dict[int, str]) -> dict:
    row = dict(
        image=image_name, line_number=line_no, class_id="", x_center="",
        y_center="", width="", height="", xmin="", ymin="", xmax="", ymax="",
        center_outside="", status="", explanation=""
    )
    fields = text.strip().split()
    if len(fields) != 5:
        row.update(status="malformed", explanation=f"Expected 5 fields; found {len(fields)}")
        return row
    try:
        c = int(fields[0])
        x, y, w, h = map(float, fields[1:])
    except ValueError:
        row.update(status="malformed", explanation="Invalid class ID or nonnumeric coordinate")
        return row

    row.update(class_id=c, x_center=x, y_center=y, width=w, height=h)
    if not all(math.isfinite(v) for v in (x, y, w, h)):
        row.update(status="nonfinite", explanation="NaN or Infinity")
        return row
    if c not in valid_classes:
        row.update(status="unknown_class", explanation=f"Class ID {c} not in policy classes")
        return row
    if w <= 0 or h <= 0:
        row.update(status="nonpositive_size", explanation="Width and height must be strictly positive")
        return row

    l, t, r, b = x - w / 2, y - h / 2, x + w / 2, y + h / 2
    row.update(xmin=l, ymin=t, xmax=r, ymax=b, center_outside=(x < 0 or x > 1 or y < 0 or y > 1))

    eps = 1e-5
    if r <= 0 or b <= 0 or l >= 1 or t >= 1:
        row.update(status="fully_outside", explanation="Box has no positive-area overlap with image")
    elif l < -eps or t < -eps or r > 1 + eps or b > 1 + eps:
        row.update(status="partially_outside", explanation="Box crosses at least one image boundary")
    else:
        row.update(status="in_bounds", explanation="Geometrically within image")
    return row

def check_box_count_anomalies(image_rows: list[dict], policy: QAPolicy) -> list[Issue]:
    """Flags suspiciously identical non-zero annotation counts across many frames."""
    issues: list[Issue] = []
    min_imgs = policy.gate_rules.get("flag_identical_box_counts_min_images", 10)
    counts = Counter(r["total_rows"] for r in image_rows if r["paired"] and r["total_rows"] > 0)
    for box_count, num_images in counts.items():
        if num_images >= min_imgs and num_images == len([r for r in image_rows if r["paired"]]):
            issues.append(Issue(
                code="IDENTICAL_BOX_COUNT_ALL_FRAMES",
                severity="WARNING",
                location="dataset",
                message=f"All {num_images} paired frames have exactly {box_count} annotations (possible missing visibility filter).",
                details={"box_count": box_count, "frame_count": num_images},
            ))
    return issues