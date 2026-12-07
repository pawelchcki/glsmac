"""Compare verified Classic and SMAX tactical traces by contract and typed input."""
import argparse
from collections import Counter

from classic_smac.edition_matrix import CLASSIC_SHA256, SMAX_SHA256, evidence, shared_key
from classic_smac_deep.edition_matrix import compare_entries
from compare import iter_differences
from protocol import ProtocolError, canonical

TOPICS = ("strength", "defender", "promotion", "resolution", "planetary")
COLUMNS = ("equal", "smax_field", "dispatch", "diplomacy", "value", "classic_only", "smax_only")


def entries(topic, classic):
    if classic:
        name, archive, digest = "classic-smac-ct-", "smac-gog-classic-ct-", CLASSIC_SHA256
    else:
        name, archive, digest = "combat-tactical-", "smacx-gog-2.0-combat-tactical-", SMAX_SHA256
    suite = name + topic
    cases, outputs = evidence(f"cases/{suite}.json", f"observations/{archive}{topic}.json", digest)
    for case in cases:
        yield suite, case, outputs[case["id"]]


def matrix(topic):
    for row in compare_entries(entries(topic, True), entries(topic, False)):
        if row["status"] == "different":
            delta = row["differences"]
            if (topic == "strength" and len(delta) == 1 and delta[0].get("expected_missing")
                    and delta[0]["path"] == '$["battle_state"]'):
                row["difference_kind"] = "smax_field"
            elif topic == "resolution" and row["input"]["stage"] in ("adjust", "gas_decision"):
                classic, smax = row["classic_output"], row["smax_output"]
                if classic["atrocity_arguments"] and smax["atrocity_arguments"] == [*classic["atrocity_arguments"], 0]:
                    paths = {d["path"] for d in delta}
                    if paths == {'$["atrocity_arguments"].length'}:
                        row["difference_kind"] = "dispatch"
                    elif all(path == '$["atrocity_arguments"].length' or path.startswith('$["diplomacy_after"]')
                             for path in paths):
                        row["difference_kind"] = "diplomacy"
        yield row


def planetary_atrocity_pairs():
    """Compare two distinct faction fixtures while preserving their contract names."""
    right = {shared_key(case): (case, output) for _, case, output in entries("planetary", False)}
    for _, case, output in entries("planetary", True):
        if case["algorithm"] != "combat.classic_planetary_atrocity.v1":
            continue
        key = ("combat.tactical_planetary.v1", canonical(case["input"]))
        if key not in right:
            raise ProtocolError(f"missing SMAX planetary comparison for {case['id']}")
        peer, other = right[key]
        yield {"id": case["id"], "classic_algorithm": case["algorithm"], "smax_id": peer["id"],
               "smax_algorithm": peer["algorithm"], "input": case["input"], "classic_output": output,
               "smax_output": other, "differences": list(iter_differences(output, other))}


def summary_table(topics=TOPICS):
    lines = ["| Suite | Exact | SMAX-only field | Dispatch signature | Dispatch and diplomacy fixture | Other differences | Classic only | SMAX only |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    totals = Counter()

    def add(label, counts):
        lines.append("| " + label + " | " + " | ".join(f"{counts[k]:,}" for k in COLUMNS) + " |")

    for topic in topics:
        counts = Counter(row.get("difference_kind", row["status"]) for row in matrix(topic))
        add(topic, counts)
        totals.update(counts)
    add("**Total**", totals)
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", choices=TOPICS, action="append")
    parser.add_argument("--rows", choices=("all", "equal", "different", "classic_only", "smax_only"),
                        help="emit JSON lines with both IDs and every differing field")
    parser.add_argument("--planetary-atrocity", action="store_true", help="compare the terrestrial and alien event fixtures")
    args = parser.parse_args()
    if args.planetary_atrocity:
        for row in planetary_atrocity_pairs():
            print(canonical(row))
        return
    topics = args.topic or TOPICS
    if args.rows is None:
        print(summary_table(topics))
    else:
        for topic in topics:
            for row in matrix(topic):
                if args.rows in ("all", row["status"]):
                    print(canonical(dict(topic=topic, **row)))


if __name__ == "__main__":
    main()
