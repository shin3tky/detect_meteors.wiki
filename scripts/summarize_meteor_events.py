"""Compare appearance and following-pair trail matches in saved benchmark logs."""

import argparse
import json
from pathlib import Path

from summarize import (
    line_trail_evidence,
    load_pairs,
    region_trail_evidence,
    trail_coverage,
)

SERIES = {"A": "bundled", "B": "gemini2021", "C": "late2024"}
METHODS = ("hough", "dog_lsd", "region")


def pair_evidence(label, row, method):
    if method == "hough":
        coverage = trail_coverage(
            label, [(line[:2], line[2:]) for line in row["lines"]]
        )
    elif method == "region":
        coverage = region_trail_evidence(label, row)["accepted_coverage"]
    else:
        coverage = line_trail_evidence(label, row, "lsd")["accepted_coverage"]
    candidate = row["is_candidate"]
    return {
        "candidate": candidate,
        "coverage": coverage,
        "match": candidate and coverage >= 0.5,
    }


def summarize_events(root):
    benchmark = json.loads((root / "summary.json").read_text())
    result = {}
    for series, source in SERIES.items():
        sequence = benchmark["sequences"][source]
        directory = root / source
        frames = sorted(p.name for p in (directory / "raw").glob("*.ORF"))
        reports = {
            method: load_pairs(directory / f"{method}-1" / "pairs.jsonl", frames)
            for method in METHODS
        }
        events = []
        for label in sequence["labels"]:
            current = label["current"]
            index = frames.index(current)
            if (
                not 0 < index < len(frames) - 1
                or frames[index - 1] != label["previous"]
            ):
                raise ValueError(
                    f"Missing adjacent pair for {current} in sequence {series}"
                )
            following = frames[index + 1]
            pairs = {}
            for method, rows in reports.items():
                appearance = pair_evidence(label, rows[current], method)
                disappearance = pair_evidence(label, rows[following], method)
                pairs[method] = {
                    "appearance": appearance,
                    "following": disappearance,
                    "event_match": appearance["match"] or disappearance["match"],
                }
            events.append(
                {
                    "appearance_frame": current,
                    "following_frame": following,
                    "methods": pairs,
                }
            )
        result[series] = {"input_sha256": sequence["input_sha256"], "events": events}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benchmark_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize_events(args.benchmark_dir), indent=2))
