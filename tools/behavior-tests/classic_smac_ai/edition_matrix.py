"""Compare complete repeat-2 Classic and SMAX strategic AI observations."""

import argparse
from collections import Counter, defaultdict

from classic_smac.edition_matrix import CLASSIC_SHA256, SMAX_SHA256, evidence
from classic_smac_deep.edition_matrix import compare_entries
from protocol import canonical


TOPICS = ("social", "production", "governor", "diplomacy", "colony")


def entries(topic, *, classic):
    if classic:
        suite, archive, digest = f"classic-smac-ai-{topic}", f"smac-gog-classic-ai-{topic}", CLASSIC_SHA256
    else:
        suite, archive, digest = f"ai-strategy-{topic}", f"smacx-gog-2.0-ai-strategy-{topic}", SMAX_SHA256
    cases, outputs = evidence(f"cases/{suite}.json", f"observations/{archive}.json", digest)
    for case in cases:
        yield suite, case, outputs[case["id"]]


def matrix(topic):
    return compare_entries(entries(topic, classic=True), entries(topic, classic=False))


def summary_table():
    lines = ["| Suite and algorithm | Exact | Different | Classic only | SMAX only |",
             "| --- | ---: | ---: | ---: | ---: |"]
    total = Counter()
    for topic in TOPICS:
        groups = defaultdict(Counter)
        for row in matrix(topic):
            groups[row["algorithm"]][row["status"]] += 1
        for algorithm, counts in sorted(groups.items()):
            lines.append(table_row(f"{topic} · `{algorithm}`", counts))
            total.update(counts)
    lines.append(table_row("**Total**", total))
    return "\n".join(lines)


def table_row(title, counts):
    columns = (counts[k] for k in ("equal", "different", "classic_only", "smax_only"))
    return f"| {title} | " + " | ".join(f"{n:,}" for n in columns) + " |"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", choices=TOPICS)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--table", action="store_true", help="print the complete Markdown table (default)")
    output.add_argument("--rows", choices=("all", "equal", "different", "classic_only", "smax_only"))
    args = parser.parse_args()
    if args.rows:
        for topic in (args.topic,) if args.topic else TOPICS:
            for row in matrix(topic):
                if args.rows in ("all", row["status"]):
                    print(canonical(dict(topic=topic, **row)))
    elif args.topic:
        parser.error("--topic requires --rows")
    else:
        print(summary_table())


if __name__ == "__main__":
    main()
