"""Compare the ordered, repeat-verified Classic and SMAX checkpoints using system Python."""

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
import re

from compare import iter_differences, read_json, validate_observations
from generate_classic_smac_chain_cases import PAIRS
from protocol import ProtocolError, canonical, fingerprint, probe_request
from unicorn_runtime import EXECUTABLE_EDITIONS


ROOT = Path(__file__).resolve().parents[1]
REPORT = Path(__file__).with_name("edition-diff-chained.md")


@dataclass
class Checkpoint:
    name: str
    different: int = 0
    fields: Counter = field(default_factory=Counter)
    witnesses: dict = field(default_factory=dict)


@dataclass
class Comparison:
    cases: int
    checkpoints: list
    different_cases: int = 0


def load_evidence(stem, record_stem, edition):
    suite = read_json(ROOT / "cases" / f"{stem}.json")
    record = read_json(ROOT / "observations" / f"{record_stem}.json")
    outputs = validate_observations(record, suite)
    ref = record["reference"]
    if EXECUTABLE_EDITIONS.get(ref["executable_sha256"]) != edition or record["repeat"] != 2:
        raise ProtocolError(f"{stem} requires repeat-2 {edition} evidence")
    cases = {case["id"]: case for case in probe_request(suite)["cases"]}
    if {case["algorithm"] for case in cases.values()} != {ref.get("contract")}:
        raise ProtocolError(f"{stem} has conflicting contract identifiers")
    return cases, outputs


def ordered_chain(output):
    if set(output) != {"checkpoints"}:
        raise ProtocolError("expected exactly one checkpoints array")
    chain = output["checkpoints"]
    if not isinstance(chain, list) or not chain or any(
        not isinstance(row, dict) or type(row.get("step")) is not str or not row["step"] for row in chain
    ):
        raise ProtocolError("expected an ordered array of named checkpoints")
    return chain


def compare_pair(classic_cases, classic, smax_cases, smax):
    if canonical(classic_cases) != canonical(smax_cases):
        raise ProtocolError("Classic and SMAX case IDs, algorithms or inputs differ")
    first = next(iter(smax.values()))
    steps = [Checkpoint(row["step"]) for row in ordered_chain(first)]
    expected = [step.name for step in steps]
    result = Comparison(len(classic_cases), steps)
    for case_id in sorted(classic_cases):
        left = ordered_chain(classic[case_id])
        right = ordered_chain(smax[case_id])
        if [row["step"] for row in left] != expected or [row["step"] for row in right] != expected:
            raise ProtocolError(f"{case_id} has missing, extra or reordered checkpoints")
        case_differs = False
        for step, a, b in zip(steps, left, right, strict=True):
            fields = set()
            for delta in iter_differences(a, b):
                path = delta["path"]
                # Count a repeated field once per case/checkpoint, retaining a concrete array index.
                group = re.sub(r"\[\d+\]", "[*]", path)
                fields.add(group)
                step.witnesses.setdefault(group, (case_id, delta))
            if fields:
                step.different += 1
                step.fields.update(fields)
                case_differs = True
        result.different_cases += case_differs
    return result


def display(delta, key):
    if delta.get(key + "_missing"):
        return "absent"
    return "`" + canonical(delta[key]).replace("|", r"\|") + "`"


def render():
    lines = [
        "# Classic and Alien Crossfire chained checkpoints", "",
        "The comparison pairs cases by ID and verifies their contract and typed inputs. "
        "Each checkpoint is compared at its position in the cascade, including every nested "
        "array, field name, value and JSON type. Council queries with the same step name retain "
        "their individual positions. Both editions have repeat-2 recordings.", "",
        "| Suite | Paired cases | Cases equal throughout | Paired checkpoints | Equal | Different |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    sections = []
    total_cases = equal_cases = total_checks = equal_checks = 0
    for topic, paired in PAIRS.items():
        name = f"classic-smac-chain-{topic}"
        other_name = f"chained-scenarios-{paired}"
        classic_record = f"smac-gog-classic-chain-{topic}"
        smax_record = f"smacx-gog-2.0-{other_name}"
        cases, classic = load_evidence(name, classic_record, "classic")
        other_cases, smax = load_evidence(other_name, smax_record, "alien-crossfire")
        comparison = compare_pair(cases, classic, other_cases, smax)
        count = comparison.cases
        total = count * len(comparison.checkpoints)
        different = sum(step.different for step in comparison.checkpoints)
        total_cases += count
        equal_cases += count - comparison.different_cases
        total_checks += total
        equal_checks += total - different
        lines.append(f"| [{topic}](#{topic}) | {count:,} | {count-comparison.different_cases:,} | "
                     f"{total:,} | {total-different:,} | {different:,} |")
        sections += [
            "", f"## {topic.capitalize()}", "",
            f"[Classic cases](../cases/{name}.json) · [Classic recording](../observations/{classic_record}.json) · "
            f"[SMAX cases](../cases/{other_name}.json) · [SMAX recording](../observations/{smax_record}.json)", "",
        ]
        if topic == "diplomacy":
            sections += [
                "Faction 1 has the alien trait in the SMAX fixture. Classic uses human-species factions "
                "in all seven slots. Position 4 captures Classic's ordinary sanction notice `ATROCITY`. "
                "Positions 9 and 10 query faction 1's vote weight and eligibility, and positions 16 and "
                "19 query factions 3 and 4 for eligibility. The sanction amounts and final probe quotes "
                "agree for these inputs. [Diplomacy contract](diplomacy.md)", "",
            ]
        sections += ["| Position | Checkpoint | Equal | Different |", "| ---: | --- | ---: | ---: |"]
        for n, step in enumerate(comparison.checkpoints, 1):
            sections.append(f"| {n} | `{step.name}` | {count-step.different:,} | {step.different:,} |")
        if different:
            sections += ["", "Each field count is the number of cases differing at that position. "
                         "A wildcard groups array indices. Each witness gives the exact index where applicable.", "",
                         "| Position | Differing field | Cases | Witness case and path | Classic | SMAX |",
                         "| ---: | --- | ---: | --- | --- | --- |"]
            for n, step in enumerate(comparison.checkpoints, 1):
                for group, hits in sorted(step.fields.items()):
                    case_id, delta = step.witnesses[group]
                    sections.append(f"| {n} | `{group}` | {hits:,} | `{case_id}` `{delta['path']}` | "
                                    f"{display(delta, 'expected')} | {display(delta, 'actual')} |")
        sections += ["", "SHA-256 of the keyed case inputs and of each edition's keyed checkpoint outputs.", "",
                     f"- Paired inputs `{fingerprint(cases)}`",
                     f"- Classic outputs `{fingerprint(classic)}`",
                     f"- SMAX outputs `{fingerprint(smax)}`"]
    lines.append(f"| **Total** | **{total_cases:,}** | **{equal_cases:,}** | **{total_checks:,}** | "
                 f"**{equal_checks:,}** | **{total_checks-equal_checks:,}** |")
    return "\n".join(lines + sections) + "\n"


if __name__ == "__main__":
    print(render(), end="")
