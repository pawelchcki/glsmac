r"""Explain two raw game.state_trace.v1 outputs against one case input.

python3 tools/behavior-tests/state_trace/profiles/diff_explainer.py \
    --case-input input.json --reference expected.json --candidate actual.json \
    --format markdown

Use --format json for all changes. Optional --random-bounds accepts a JSON array
such as [{"checkpoint":"opening","path":["research","players","amber","accumulated"],
"min":0,"max":5}]. Each inclusive interval names one numeric observation in one
checkpoint. A bound must contain the reference value. Type changes and missing
observations fail a bound. Declared coverage gaps independently preclude
agreement. Deterministic equality applies everywhere else. Exact differences remain in the report.

Paths are JSON segment arrays starting with a state domain. The second segment
of players, units or bases is its logical ID. Workshop catalogs are keyed by
integer design slot. Ordered profile records use a nested segment: combat
[attacker,defender,occurrence], probe [actor,target,action,occurrence], presentation
[channel,id,kind,occurrence], fungal blooms [x,y,occurrence]. Occurrences start
at zero per identity in the checkpoint. Other arrays use integer wire indices.
Cascade candidates are subsequent checkpoints with unaccepted differences.
Their order provides temporal evidence only.
"""
import argparse
from collections import Counter
from difflib import SequenceMatcher
from itertools import zip_longest
import json
import math
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from compare import read_json
from protocol import ProtocolError, canonical
from state_trace.comparison_audit import ENTITY_DOMAINS
from state_trace.schema import validate_output, validate_reference_plan

MISSING = object()
EVENT_KEYS = {
    "combat_event": ("attacker", "defender"),
    "probe_event": ("actor", "target", "action"),
    "presentation": ("channel", "id", "kind"),
}


def _index_rows(rows, path, typed):
    """Key unordered core inventories and ordered, typed domain records."""
    if len(path) == 1 and path[0] in ENTITY_DOMAINS:
        return {row["id"]: row for row in rows}
    if len(path) == 3 and path[:2] == ("workshop", "players") and path[0] in typed:
        return {row["slot"]: row for row in rows}
    fields = None
    if len(path) == 2 and path[0] in typed:
        if path[1] == "events":
            fields = EVENT_KEYS.get(path[0])
        elif path == ("ecology", "fungal_blooms"):
            fields = ("x", "y")
    if fields:
        counts = Counter()
        keyed = {}
        for row in rows:
            identity = tuple(row[field] for field in fields)
            keyed[(*identity, counts[identity])] = row
            counts[identity] += 1
        return keyed
    return None


def _segments(path):
    return [list(key) if isinstance(key, tuple) else key for key in path]


def _change(left, right, path, candidate_path, kind="changed"):
    change = {"path": _segments(path), "kind": kind}
    if candidate_path != path:
        change["candidate_path"] = _segments(candidate_path)
    if left is MISSING:
        change["kind"] = "added"
    else:
        change["expected"] = left
    if right is MISSING:
        change["kind"] = "removed"
    else:
        change["actual"] = right
    return change


def _align_list(left, right):
    # Anchor unchanged JSON values around insertions in unkeyed sequences.
    if len(left) == len(right):
        yield from zip(range(len(left)), range(len(right)))
        return
    matcher = SequenceMatcher(None, [canonical(item) for item in left],
                              [canonical(item) for item in right])
    for _, i, stop_i, j, stop_j in matcher.get_opcodes():
        for offset in range(max(stop_i - i, stop_j - j)):
            yield (i + offset if i + offset < stop_i else None,
                   j + offset if j + offset < stop_j else None)


def _walk(left, right, path, actual_path, typed):
    if type(left) is not type(right):
        yield _change(left, right, path, actual_path)
        return
    positions = None
    if isinstance(left, list):
        indexed = _index_rows(left, path, typed)
        if indexed is not None:
            left = indexed
            right = _index_rows(right, path, typed)
            if path[0] not in ENTITY_DOMAINS:
                # The relative order of shared records survives insertion or
                # deletion. A swap (including tied events) is still a difference.
                positions = ({key: i for i, key in enumerate(left)},
                             {key: i for i, key in enumerate(right)})
                before = [key for key in left if key in right]
                after = [key for key in right if key in left]
                if before != after:
                    yield _change(_segments(before), _segments(after), path, actual_path, "reordered")
        else:
            for i, j in _align_list(left, right):
                yield from _walk(left[i] if i is not None else MISSING,
                                 right[j] if j is not None else MISSING,
                                 (*path, i if i is not None else j),
                                 (*actual_path, j if j is not None else i), typed)
            return
    if isinstance(left, dict):
        for key in sorted(left.keys() | right.keys()):
            for change in _walk(left.get(key, MISSING), right.get(key, MISSING),
                                (*path, key), (*actual_path, key), typed):
                if positions:
                    if key in positions[0]:
                        change["expected_index"] = positions[0][key]
                    if key in positions[1]:
                        change["actual_index"] = positions[1][key]
                yield change
    elif left != right:
        yield _change(left, right, path, actual_path)


def _typed_domains(state):
    return {key for key, value in state.items()
            if isinstance(value, dict) and value.get("schema") == f"{key}.v1"}


def _state_changes(left, right):
    typed = _typed_domains(left) & _typed_domains(right)
    core = ("turn", "map", *ENTITY_DOMAINS)
    for domain in (*core, *sorted((left.keys() | right.keys()) - set(core))):
        for change in _walk(left.get(domain, MISSING), right.get(domain, MISSING),
                            (domain,), (domain,), typed):
            yield {"domain": domain, **change}


def _lookup(state, path):
    value = state
    typed = _typed_domains(state)
    for index, key in enumerate(path):
        if isinstance(value, list):
            indexed = _index_rows(value, tuple(path[:index]), typed)
            if indexed is not None:
                value = indexed
        if isinstance(value, dict):
            value = value.get(key, MISSING)
        elif isinstance(value, list) and type(key) is int and 0 <= key < len(value):
            value = value[key]
        else:
            return MISSING
    return value


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _path_tuple(path):
    return tuple(tuple(key) if isinstance(key, list) else key for key in path)


def _path_segment(key):
    return (type(key) in (str, int) or
            isinstance(key, list) and key and all(type(part) in (str, int) for part in key))


def _assert_bounds(rules, reference, candidate):
    if not isinstance(rules, (list, tuple)):
        raise ProtocolError("random bounds must be an array of checkpoint/path/min/max objects")
    assertions = {}
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"checkpoint", "path", "min", "max"}:
            raise ProtocolError("random bound requires checkpoint, path, min and max")
        cp, path, low, high = (rule[k] for k in ("checkpoint", "path", "min", "max"))
        if (type(cp) is not str or cp not in reference or not isinstance(path, list) or not path
                or type(path[0]) is not str or not all(_path_segment(k) for k in path)):
            raise ProtocolError("random bound requires a reference checkpoint and a state path")
        key = cp, _path_tuple(path)
        if key in assertions:
            raise ProtocolError(f"duplicate random bound at {cp} {path}")
        expected = _lookup(reference[cp]["state"], key[1])
        if not all(_number(v) for v in (expected, low, high)) or not low <= expected <= high:
            raise ProtocolError(f"bound must include numeric reference at {cp} {path}")
        point = candidate.get(cp)
        aligned = point and point["after_action"] == reference[cp]["after_action"]
        actual = _lookup(point["state"], key[1]) if aligned else MISSING
        ok = type(actual) is type(expected) and low <= actual <= high
        observations = {"expected": expected}
        if actual is not MISSING:
            observations["actual"] = actual
        assertions[key] = {**rule, **observations, "passed": ok}
    return assertions


def _timeline(reference, candidate):
    """Merge plan positions while identifying unlike IDs before comparing state."""
    shared = reference.keys() & candidate.keys()
    left, right = iter(reference), iter(candidate)
    wanted, got = next(left, None), next(right, None)
    while wanted is not None or got is not None:
        if wanted is not None and wanted not in shared:
            yield wanted, None
            wanted = next(left, None)
        elif got is not None and got not in shared:
            yield got, None
            got = next(right, None)
        else:
            yield wanted, got
            wanted, got = next(left, None), next(right, None)


def _plan_difference(expected, actual):
    def identity(point):
        return {"id": point["id"], "after_action": point["after_action"],
                "turn": point["state"]["turn"]} if point else None

    for index, (left, right) in enumerate(zip_longest(expected.values(), actual.values())):
        if (left is None or right is None or left["id"] != right["id"]
                or left["after_action"] != right["after_action"]):
            return {"index": index, "expected": identity(left), "actual": identity(right)}
    return None


def _checkpoint_changes(cp, left, right, observed_order):
    if left is None or right is None:
        entry = right if left is None else left
        identity = {"id": cp, "after_action": entry["after_action"]}
        yield {"domain": "checkpoints", **_change(identity if left else MISSING,
               identity if right else MISSING, (), ())}
        return
    if observed_order != cp:
        yield {"domain": "checkpoints", **_change(cp, observed_order, (), (), "reordered")}
    if left["after_action"] != right["after_action"]:
        yield {"domain": "checkpoints", **_change(left["after_action"], right["after_action"],
                                                 ("after_action",), ("after_action",))}
        return
    yield from _state_changes(left["state"], right["state"])


def explain_diff(reference, candidate, case_input, *, random_bounds=()):
    """Compare supplied checkpoint observations, with exact comparisons by default."""
    expected = {p["id"]: p for p in validate_reference_plan(reference, case_input)}
    actual = {p["id"]: p for p in validate_output(candidate, case_input)}
    bounds = _assert_bounds(random_bounds, expected, actual)
    checkpoints, gaps, cascade = [], [], []
    first = first_unaccepted = None
    exact_count = failed_count = 0
    for cp, observed_order in _timeline(expected, actual):
        left, right = expected.get(cp), actual.get(cp)
        point = left or right
        turn = point["state"]["turn"]
        changes = []
        for side, entry in (("reference", left), ("candidate", right)):
            if entry:
                gaps.extend({"checkpoint": cp, "turn": entry["state"]["turn"], "side": side, "domain": name}
                            for name, seen in sorted(entry["coverage"].items()) if not seen)
        for change in _checkpoint_changes(cp, left, right, observed_order):
            rule = bounds.get((cp, _path_tuple(change["path"])))
            # A positional array edit can align an unchanged suffix at a
            # different index. Its assertion still names the original index.
            same_field = change["kind"] == "changed" and "candidate_path" not in change
            change["assertion"] = "bounded_random" if rule and same_field else "deterministic"
            accepted = bool(rule and same_field and rule["passed"])
            change["accepted"] = accepted
            changes.append(change)
            failed_count += not accepted
        exact_count += len(changes)
        if changes and first is None:
            first = {"checkpoint": cp, "turn": turn, **changes[0],
                     "domains": sorted({d["domain"] for d in changes})}
        unaccepted = [d for d in changes if not d["accepted"]]
        if unaccepted:
            domains = sorted({d["domain"] for d in unaccepted})
            if first_unaccepted is None:
                first_unaccepted = {"checkpoint": cp, "turn": turn, **unaccepted[0], "domains": domains}
            else:
                cascade.append({"checkpoint": cp, "turn": turn, "domains": domains})
        checkpoints.append({"checkpoint": cp, "turn": turn, "after_action": point["after_action"],
                            "candidate_turn": right["state"]["turn"] if right else None,
                            "changes": changes})
    failed = failed_count or any(not rule["passed"] for rule in bounds.values())
    status = "mismatched" if failed else "unsupported" if gaps else "matched"
    return {"schema": "game.state_trace.profile_diff.v1", "status": status,
            "exact_difference_count": exact_count, "unaccepted_difference_count": failed_count,
            "first_divergence": first, "first_unaccepted_divergence": first_unaccepted,
            "first_plan_deviation": _plan_difference(expected, actual), "later_cascade_candidates": cascade,
            "coverage_gaps": gaps, "bounded_assertions": list(bounds.values()),
            "checkpoints": checkpoints}


def _compact(value, limit=120):
    rendered = canonical(value).replace("`", "\\u0060").replace("|", "\\u007c")
    return rendered if len(rendered) <= limit else rendered[:limit - 1] + "…"


def _domains(names):
    return ", ".join(f"`{_compact(name)[1:-1]}`" for name in names)


def _witness(change):
    expected = _compact(change["expected"]) if "expected" in change else "(absent)"
    actual = _compact(change["actual"]) if "actual" in change else "(absent)"
    return f"Path `{_compact(change['path'])}` · expected `{expected}` → actual `{actual}`."


def render_markdown(report):
    """Render a bounded digest; JSON contains the full path and value evidence."""
    count = report["exact_difference_count"]
    lines = ["# State trace diff", "", f"**{report['status']}** · exact differences {count} · "
             f"unaccepted differences {report['unaccepted_difference_count']}"]
    first = report["first_divergence"]
    if first:
        lines.extend(["", f"First divergence at **{first['checkpoint']}**, turn {first['turn']} · "
                      f"{_domains(first['domains'])}.", _witness(first)])
    failed = report["first_unaccepted_divergence"]
    if failed:
        lines.extend(["", f"First failed assertion at **{failed['checkpoint']}**, turn {failed['turn']} · "
                      f"{_domains(failed['domains'])}."])
        if first["accepted"]:
            lines.append(_witness(failed))
    plan = report["first_plan_deviation"]
    if plan:
        def checkpoint(point):
            if point is None:
                return "(absent)"
            return f"`{point['id']}` after `{point['after_action']}`, turn {point['turn']}"

        lines.extend(["", f"First plan deviation at position {plan['index'] + 1} · "
                      f"expected {checkpoint(plan['expected'])} → actual {checkpoint(plan['actual'])}."])
    later = report["later_cascade_candidates"]
    if later:
        lines.extend(["", "Later cascade candidates (checkpoint order only, causality unverified)", ""])
        for entry in later[:8]:
            lines.append(f"- {entry['checkpoint']} · turn {entry['turn']} · "
                         + _domains(entry["domains"][:8]))
        if len(later) > 8:
            lines.append(f"- {len(later) - 8} further checkpoints in JSON")
    gaps = report["coverage_gaps"]
    if gaps:
        lines.extend(["", f"Declared coverage gaps ({len(gaps)})", ""])
        for gap in gaps[:8]:
            lines.append(f"- {gap['checkpoint']} · turn {gap['turn']} · {gap['side']} · {_domains([gap['domain']])}")
    bounds = report["bounded_assertions"]
    if bounds:
        lines.extend(["", f"{sum(b['passed'] for b in bounds)}/{len(bounds)} bounded random assertions passed."])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case-input", required=True, help="raw trace case input JSON")
    parser.add_argument("--reference", required=True, help="raw reference output JSON")
    parser.add_argument("--candidate", required=True, help="raw candidate output JSON")
    parser.add_argument("--random-bounds", help="explicit per-checkpoint numeric intervals JSON")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    try:
        report = explain_diff(read_json(args.reference), read_json(args.candidate), read_json(args.case_input),
                              random_bounds=read_json(args.random_bounds) if args.random_bounds else ())
    except (OSError, ValueError) as error:
        print(f"Invalid trace or assertion: {error}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        print(render_markdown(report), end="")
    return int(report["status"] != "matched")


if __name__ == "__main__":
    sys.exit(main())
