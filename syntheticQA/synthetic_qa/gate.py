from __future__ import annotations
from .models import GateResult, Issue, QAPolicy


def evaluate_gate(summary: dict, issues: list[Issue], policy: QAPolicy) -> GateResult:
    rules = policy.gate_rules
    failed: list[str] = []
    review: list[str] = []

    unreadable = len(summary["unreadable_images"])
    if unreadable > rules["max_unreadable_images"]:
        failed.append(f"Unreadable images ({unreadable}) > max ({rules['max_unreadable_images']})")

    unpaired = len(summary["images_without_labels"]) + len(summary["labels_without_images"])
    if unpaired > rules["max_unpaired_files"]:
        failed.append(f"Unpaired files ({unpaired}) > max ({rules['max_unpaired_files']})")

    invalid_pct = summary["invalid_percent"] or 0.0
    if invalid_pct > rules["max_invalid_box_pct"]:
        failed.append(f"Invalid box rate ({invalid_pct}%) > max ({rules['max_invalid_box_pct']}%)")

    empty_pct = summary.get("empty_label_percent", 0.0)
    if empty_pct > rules["max_empty_label_pct"]:
        failed.append(f"Empty label files ({empty_pct}%) > max ({rules['max_empty_label_pct']}%)")

    exact_dups = summary["exact_duplicate_group_count"]
    if exact_dups > rules["max_exact_duplicate_groups"]:
        failed.append(f"Exact duplicate groups ({exact_dups}) > max ({rules['max_exact_duplicate_groups']})")

    near_dups = summary["all_pairs_near_duplicate_candidate_count"]
    if near_dups >= rules["review_near_duplicate_pairs"]:
        review.append(f"Near-duplicate candidate pairs detected ({near_dups})")

    for issue in issues:
        if issue.severity == "ERROR":
            failed.append(f"[{issue.code}] {issue.message}")
        elif issue.severity == "WARNING":
            review.append(f"[{issue.code}] {issue.message}")

    verdict = "FAIL" if failed else ("REVIEW" if review else "PASS")
    return GateResult(verdict=verdict, failed_rules=failed, review_triggers=review)