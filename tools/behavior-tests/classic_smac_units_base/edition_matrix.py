"""Compare complete repeat-2 outputs for the two pinned editions on shared inputs."""

import argparse
from collections import Counter, defaultdict

from classic_smac.edition_matrix import CLASSIC_SHA256, SMAX_SHA256, evidence, shared_key
from classic_smac_deep.edition_matrix import compare_entries, index
from compare import iter_differences
from generate_classic_smac_ub_lifecycle import capture_inputs
from protocol import canonical


PEERS = {
    "units": ("units-facilities-repair", "units-facilities-mobility"),
    "facilities": ("units-facilities-growth", "units-facilities-upkeep", "units-facilities-production"),
    "orbital": ("base-lifecycle-satellites", "base-lifecycle-specialists"),
    "lifecycle": ("base-lifecycle-commerce", "base-lifecycle-capture", "base-lifecycle-growth"),
}
STATUSES = ("equal", "different", "classic_only", "smax_only")


def entries(suite, classic=False):
    stem = "classic-smac-ub-" + suite if classic else suite
    prefix = "smac-gog-classic-ub-" if classic else "smacx-gog-2.0-"
    cases, outputs = evidence(f"cases/{stem}.json", f"observations/{prefix}{suite}.json",
                              CLASSIC_SHA256 if classic else SMAX_SHA256)
    for case in cases:
        yield suite, case, outputs[case["id"]]


def matrix(topic):
    expansion = (row for peer in PEERS[topic] for row in entries(peer))
    return compare_entries(entries(topic, classic=True), expansion)


def capture_projection():
    """Compare common capture fields after explicitly removing expansion-only input controls."""
    classic = index(row for row in entries("lifecycle", classic=True)
                    if row[1]["algorithm"] == "base_lifecycle.capture.v1")
    for _, case, output in entries("base-lifecycle-capture"):
        normalized = capture_inputs(case["input"])
        key = shared_key(dict(case, input=normalized))
        if key == shared_key(case):
            continue
        peers = classic.get(key, [])
        row = dict(smax_id=case["id"], classic_ids=[c["id"] for _, c, _ in peers],
                   input_changes=list(iter_differences(case["input"], normalized)))
        if not peers:
            yield dict(row, status="no_classic_counterpart")
            continue
        compared = dict(output, bases=[dict(base, facilities=[f for f in base["facilities"] if f <= 33])
                                       for base in output["bases"]])
        delta = list(iter_differences(peers[0][2], compared))
        yield dict(row, status="different" if delta else "equal", differences=delta)


def summary(topics):
    lines = ["| Suite | Contract | Exact | Different | Classic only | SMAX only |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    total = Counter()
    for topic in topics:
        counts = defaultdict(Counter)
        for row in matrix(topic):
            counts[row["algorithm"]][row["status"]] += 1
        for alg, count in sorted(counts.items()):
            cells = " | ".join(f"{count[s]:,}" for s in STATUSES)
            lines.append(f"| {topic} | `{alg}` | {cells} |")
            total.update(count)
    cells = " | ".join(f"{total[s]:,}" for s in STATUSES)
    lines.append(f"| **Total** | | {cells} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", action="append", choices=PEERS)
    parser.add_argument("--rows", choices=("all", *STATUSES),
                        help="emit input, peer IDs and complete structural differences as JSON lines")
    parser.add_argument("--capture-projection", action="store_true",
                        help="emit the separate capture comparison with changed fixtures and filtered facility readback")
    args = parser.parse_args()
    if args.capture_projection:
        for row in capture_projection():
            print(canonical(row))
        return
    topics = args.topic or PEERS
    if args.rows is None:
        print(summary(topics))
    else:
        for topic in topics:
            for row in matrix(topic):
                if args.rows in ("all", row["status"]):
                    print(canonical(dict(topic=topic, **row)))


if __name__ == "__main__":
    main()
