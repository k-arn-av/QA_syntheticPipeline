#!/usr/bin/env python3
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from synthetic_qa.models import QAPolicy
from synthetic_qa.pipeline import run_audit


def main() -> int:
    parser = argparse.ArgumentParser(description="Portable Synthetic Vision Dataset QA Gate")
    parser.add_argument("--dataset", type=Path, required=True, help="Dataset folder containing images/ and labels/")
    parser.add_argument("--out", type=Path, required=True, help="Output directory (must be outside dataset)")
    parser.add_argument("--policy", type=Path, default=Path("policy.json"), help="Path to QA policy JSON")
    parser.add_argument("--overlays", type=int, default=5, help="Max sample overlay images to generate")
    args = parser.parse_args()

    policy = QAPolicy.from_json(args.policy)
    summary, gate = run_audit(args.dataset, args.out, policy, max_overlays=args.overlays)

    print(f"=== DATASET QA VERDICT: {gate.verdict} ===")
    print(f"Paired images : {summary['paired_images']} / {summary['images']}")
    print(f"Annotations   : {summary['annotation_rows']} (invalid: {summary['invalid_percent']}%)")
    print(f"Exact dups    : {summary['exact_duplicate_group_count']}")
    print(f"Near dups     : {summary['all_pairs_near_duplicate_candidate_count']}")

    if gate.failed_rules:
        print("\n[FAIL TRIGGERS]")
        for rule in gate.failed_rules:
            print(f"  - {rule}")
    if gate.review_triggers:
        print("\n[REVIEW TRIGGERS]")
        for trig in gate.review_triggers:
            print(f"  - {trig}")

    print(f"\nReport saved to: {args.out.resolve()}")
    return {"PASS": 0, "REVIEW": 2, "FAIL": 1}[gate.verdict]


if __name__ == "__main__":
    sys.exit(main())