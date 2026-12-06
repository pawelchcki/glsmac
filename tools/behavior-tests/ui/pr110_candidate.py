#!/usr/bin/env python3
"""Replay the three compact zoom and pause cases against the supplied WASM runtime."""

import argparse
from pathlib import Path

import pr110_pause_candidate as pause
import pr110_zoom_candidate as zoom
from pr110_replay import read_cases


def replay(runtime):
    case_count = checkpoints = comparisons = 0
    for slug, adapter in (
        ("crossfire-map-zoom-presets", zoom),
        ("crossfire-pause-at-turn-end", pause),
    ):
        results = adapter.replay(runtime)
        cases = read_cases(slug)
        if set(results) != {case["id"] for case, _ in cases}:
            raise ValueError(f"{slug} emitted an unexpected set of cases")
        for case, output in cases:
            case_id = case["id"]
            counts = results[case_id]
            if list(counts) != [point["id"] for point in output["trace"]]:
                raise ValueError(f"{case_id} checkpoint order differs from the recording")
            if any(type(n) is not int or n < 1 for n in counts.values()):
                raise ValueError(f"{case_id} has a checkpoint without runtime comparisons")
            print(f"{case_id}: {len(counts)} checkpoints, {sum(counts.values())} comparisons")
            case_count += 1
            checkpoints += len(counts)
            comparisons += sum(counts.values())
    print(f"{case_count} cases, {checkpoints} checkpoints, {comparisons} comparisons matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
