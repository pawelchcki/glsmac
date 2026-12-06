"""Join verified edition records by algorithm and typed public input."""

import argparse
from collections import Counter, defaultdict

from classic_smac.edition_matrix import CLASSIC_SHA256, SMAX_SHA256, evidence, shared_key
from compare import iter_differences
from protocol import ProtocolError, canonical

SOURCES = {
    "diplomacy": tuple("diplomacy-probe-" + name for name in ("atrocity", "council", "friction", "morale", "pricing")),
    "combat-world": ("combat-artillery", "combat-interception", "world-movement", "world-design-costs"),
    "ai-map": ("ai-mapgen-map",),
    "ecology-garrison": ("economy-ecology", "economy-garrison"),
    "ai-mapgen": tuple("ai-mapgen-" + name for name in ("tech", "design", "score", "zoc")),
}


def entries(suite, classic=False):
    prefix = "smac-gog-classic-deep-" if classic else "smacx-gog-2.0-"
    cases_name = "classic-smac-deep-" + suite if classic else suite
    cases, outputs = evidence(f"cases/{cases_name}.json", f"observations/{prefix}{suite}.json",
                              CLASSIC_SHA256 if classic else SMAX_SHA256)
    for case in cases:
        yield (suite, case, outputs[case["id"]])


def index(records):
    result = defaultdict(list)
    for entry in records:
        key = shared_key(entry[1])
        if key in result and canonical(result[key][0][2]) != canonical(entry[2]):
            raise ProtocolError(f"conflicting duplicate input in {entry[0]} for {entry[1]['id']}")
        result[key].append(entry)
    return result


def compare_entries(classic, expansion):
    """Count every Classic row once. Retain every equivalent SMAX archive ID."""
    left, right = index(classic), index(expansion)
    for key in sorted(left.keys() | right.keys()):
        peers = right.get(key, [])
        if key not in left:
            for suite, case, _ in peers:
                yield {"status": "smax_only", "algorithm": key[0], "input": case["input"],
                       "smax": [[suite, case["id"]]]}
            continue
        for _, case, classic_out in left[key]:
            row = {"algorithm": key[0], "id": case["id"], "input": case["input"],
                   "smax": [[suite, other["id"]] for suite, other, _ in peers]}
            if not peers:
                row["status"] = "classic_only"
            else:
                smax_out = peers[0][2]
                delta = list(iter_differences(classic_out, smax_out))
                row["status"] = "different" if delta else "equal"
                if delta:
                    row.update(classic_output=classic_out, smax_output=smax_out, differences=delta)
                    if (key[0] == "combat.artillery_strengths.v1" and len(delta) == 1
                            and delta[0]["path"] == '$["battle_state"]' and delta[0].get("expected_missing")):
                        row["difference_kind"] = "smax_only_field"
                    else:
                        row["difference_kind"] = "value"
            yield row


def matrix(topic):
    return compare_entries(entries(topic, classic=True),
                           (entry for source in SOURCES[topic] for entry in entries(source)))


def atrocity_projection():
    """Compare corresponding event fields across the two different species fixtures."""
    expansion = index(entries("diplomacy-probe-atrocity"))
    for _, case, classic in entries("diplomacy", classic=True):
        if case["algorithm"] != "diplomacy.classic_two_party_atrocity.v1":
            continue
        peers = expansion.get(("diplomacy.two_party_atrocity.v1", canonical(case["input"])))
        if not peers:
            raise ProtocolError(f"missing expansion atrocity fixture for {case['id']}")
        observed = dict(classic)
        checkpoint = observed.pop("checkpoint")
        if checkpoint == "before_sanction_notice":
            observed["sanctions"] = observed.pop("sanctions_after_notice")
        elif checkpoint != "return":
            raise ProtocolError("unknown Classic atrocity checkpoint")
        smax = peers[0][2]
        yield {"id": case["id"], "input": case["input"], "checkpoint": checkpoint,
               "smax": [[source, other["id"]] for source, other, _ in peers],
               "classic_output": classic, "projection": observed, "smax_output": smax,
               "differences": list(iter_differences(observed, smax))}


def summary_table():
    lines = ["| Suite and algorithm | Exact | SMAX-only field | Different values | Classic only | SMAX only |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    totals = Counter()
    keys = ("equal", "smax_only_field", "value", "classic_only", "smax_only")

    def format_row(label, counts):
        return "| " + label + " | " + " | ".join(f"{counts[k]:,}" for k in keys) + " |"

    for topic in SOURCES:
        summary = defaultdict(Counter)
        for row in matrix(topic):
            summary[row["algorithm"]][row.get("difference_kind", row["status"])] += 1
        for algorithm, counts in sorted(summary.items()):
            lines.append(format_row(f"{topic} · `{algorithm}`", counts))
            totals.update(counts)
    lines.append(format_row("**Total**", totals))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", choices=SOURCES, action="append")
    parser.add_argument("--rows", choices=("all", "different", "equal", "classic_only", "smax_only"),
                        help="emit JSON lines with evidence IDs and complete structural differences")
    parser.add_argument("--table", action="store_true", help="print the complete Markdown comparison table")
    parser.add_argument("--atrocity-projection", action="store_true", help="print the separate cross-contract comparison")
    args = parser.parse_args()
    if args.atrocity_projection:
        for row in atrocity_projection():
            print(canonical(row))
        return
    if args.table:
        print(summary_table())
        return
    for topic in args.topic or SOURCES:
        summary = defaultdict(Counter)
        for row in matrix(topic):
            summary[row["algorithm"]][row["status"]] += 1
            if args.rows in ("all", row["status"]):
                print(canonical(dict(topic=topic, **row)))
        if args.rows is None:
            for algorithm, counts in sorted(summary.items()):
                print(topic, algorithm, canonical(counts))


if __name__ == "__main__":
    main()
