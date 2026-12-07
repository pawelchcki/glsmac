"""Compare complete repeat-2 outputs on identical public inputs across editions."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from compare import iter_differences, read_json, validate_observations
from protocol import ProtocolError, canonical
from classic_smac.runtime import EXECUTABLE_SHA256 as CLASSIC_SHA256
from generate_classic_smac_core import SOURCES as CORE_SOURCES
from original import EXECUTABLE_SHA256 as SMAX_SHA256


ROOT = Path(__file__).resolve().parents[1]


def standard_reference(topic):
    prefix = "" if topic.startswith("human-research-cost") else "smacx-gog-2.0-"
    return f"cases/{topic}.json", f"observations/{prefix}{topic}.json"


SMAX_REFERENCES = {
    "core": [standard_reference(topic) for topic in CORE_SOURCES],
    "combat": [standard_reference("combat-" + topic) for topic in ("terrain", "psi", "morale")]
              + [("combat/basic-strengths-cases.json", "combat/smacx-gog-2.0-basic-strengths.json")],
    "economy": [standard_reference("economy-" + topic) for topic in ("social", "hurry", "energy")],
    "tiles": [("economy/cases/" + topic + ".json", "economy/observations/smacx-gog-2.0-" + topic + ".json")
              for topic in ("base-square-resources", "land-worker-resources")],
}


def evidence(cases_path, record_path, digest):
    suite = read_json(ROOT / cases_path)
    record = read_json(ROOT / record_path)
    outputs = validate_observations(record, suite)
    if record["repeat"] != 2 or record["reference"]["executable_sha256"] != digest:
        raise ProtocolError(f"wrong edition or repeat count in {record_path}")
    return suite["cases"], outputs


def shared_key(case):
    return case["algorithm"], canonical(case["input"])


def matrix(topic):
    expansion = {}
    for case_path, record_path in SMAX_REFERENCES[topic]:
        cases, outputs = evidence(case_path, record_path, SMAX_SHA256)
        for case in cases:
            key = shared_key(case)
            output = outputs[case["id"]]
            if key in expansion:
                if canonical(expansion[key][2]) != canonical(output):
                    raise ProtocolError(f"conflicting SMAX results for {case['id']}")
            else:
                expansion[key] = record_path, case["id"], output

    cases, outputs = evidence(f"cases/classic-smac-{topic}.json",
                              f"observations/smac-gog-classic-{topic}.json", CLASSIC_SHA256)
    summary = defaultdict(Counter)
    changes = []
    for case in cases:
        counts = summary[case["algorithm"]]
        other = expansion.get(shared_key(case))
        if other is None:
            counts["unpaired"] += 1
            continue
        record_path, expansion_id, expansion_out = other
        classic_out = outputs[case["id"]]
        delta = list(iter_differences(classic_out, expansion_out))
        if delta:
            counts["different"] += 1
            changes.append({"id": case["id"], "input": case["input"], "algorithm": case["algorithm"],
                            "smax_case": expansion_id, "smax_evidence": record_path,
                            "classic": classic_out, "smax": expansion_out, "differences": delta})
        else:
            counts["equal"] += 1
    return dict(summary), changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", choices=SMAX_REFERENCES, action="append")
    parser.add_argument("--differences", action="store_true", help="print both outputs and every changed field")
    args = parser.parse_args()
    for topic in args.topic or SMAX_REFERENCES:
        summary, changes = matrix(topic)
        for algorithm, counts in sorted(summary.items()):
            print(f"{topic:<7} {algorithm:<48} {counts['equal']:>5} equal  "
                  f"{counts['different']:>4} different  {counts['unpaired']:>4} unpaired")
        if args.differences:
            for change in changes:
                print(canonical(change))


if __name__ == "__main__":
    main()
