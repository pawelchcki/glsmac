#!/usr/bin/env python3
"""Inventory trace inputs and repeat-bound original records, without executing either game.

Catalogs bind their named pair. Unlisted records bind by canonical suite hash
within their collection. A case-only suite is an observation gap. Archive,
rejected and draft records retain integrity checks and receive no coverage
credit. Bare archived runs have no repeat or case bindings.

The domain table counts top-level payloads at validated game.state_trace.v1
checkpoints. An absent optional domain is unobserved, even if a different
contract in the repository covers part of that mechanic.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

from compare import read_json, validate_observations, validate_reference_metadata
from protocol import ProtocolError, fingerprint, probe_request
from state_trace.domain_schemas import DOMAIN_NAMES
from state_trace.schema import ALGORITHM, validate_input, validate_reference_output
from trace_catalog import (
    archived_catalogs, check_reference_outputs, documents, domain_for, entries_for_catalog,
    executable_pins, reference_edition,
)
from unicorn_runtime import EXECUTABLE_EDITIONS


ROOT = Path(__file__).resolve().parent
EXCLUDED = {"reference-archives", "reference-drafts", "rejected"}


def _collection(path):
    if path.parent.name in ("observations", "cases"):
        return path.parent.parent
    return path.parent


def _file_role(path):
    """Conventional locations bind a file's role even when its envelope is damaged."""
    for parent in path.parents:
        if parent.name in ("cases", "observations"):
            return parent.name
    if path.name == "cases.json" or path.name.endswith("-cases.json"):
        return "cases"
    if (path.name == "observations.json" or path.name.endswith("-observations.json")
            or path.name.startswith(("smac-gog-", "smacx-gog-"))):
        return "observations"
    return None


def _named_inputs(path):
    name = re.sub(r"^(smacx-gog-[0-9.]+-|smac-gog-)", "", path.name)
    if path.parent.name == "observations":
        return [path.parent.parent / "cases" / name]
    names = [Path(name).stem + "-cases.json"]
    if re.search(r"(^|-)observations(?=-|\.)", name):
        names.append(re.sub(r"(^|-)observations(?=-|\.)", r"\1cases", name))
    return [path.parent / name for name in names]


def _archived_run(value, path, pins):
    shared = {"version", "kind", "source_artifact_directory", "observations"}
    if set(value) == shared | {"reference"}:
        validate_reference_metadata(value["reference"])
        reference_edition(value["reference"], path, [], pins)
    elif set(value) == shared | {"executable_sha256", "adapter_sha256"}:
        digest = value["executable_sha256"]
        if not isinstance(digest, str) or digest not in pins:
            raise ProtocolError(f"unrecognized archived executable SHA-256 {digest}")
        adapter = value["adapter_sha256"]
        if not isinstance(adapter, str) or not re.fullmatch(r"[a-f0-9]{64}", adapter):
            raise ProtocolError("invalid unbound archive adapter SHA-256")
    else:
        raise ProtocolError("invalid unbound archive fields")
    if (type(value["version"]) is not int or value["version"] != 1
            or not isinstance(value["observations"], list)
            or any(not isinstance(row, dict) or set(row) != {"id", "output"}
                   for row in value["observations"])):
        raise ProtocolError("invalid unbound archive rows or version")
    ids = set()
    for row in value["observations"]:
        case_id = row["id"]
        if not isinstance(case_id, str) or not case_id or case_id in ids or not isinstance(row["output"], dict):
            raise ProtocolError("invalid or duplicate unbound archive observation")
        ids.add(case_id)
    check_reference_outputs((row["id"], row["output"]) for row in value["observations"])


def _frozen_json(root, path, value):
    """Check exact bytes of public JSON artifacts named by a reference manifest."""
    files = value.get("files")
    if type(value.get("version")) is not int or value["version"] != 1 or not isinstance(files, dict) or not files:
        raise ProtocolError("invalid frozen reference manifest")
    bindings = list(files.items())
    if "frozen_original_dependency_manifest" in value:
        dependency = value["frozen_original_dependency_manifest"]
        if not isinstance(dependency, dict) or not isinstance(dependency.get("path"), str):
            raise ProtocolError("invalid frozen dependency manifest")
        bindings.append((dependency["path"], dependency.get("sha256")))
    base = (root / path.parent).resolve()
    checked = 0
    for name, digest in bindings:
        relative = Path(name)
        if (relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name
                or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
            raise ProtocolError(f"invalid frozen file binding {name!r}")
        if relative.suffix != ".json":
            continue
        target = (base / relative).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise ProtocolError(f"missing or external frozen JSON file {name}")
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ProtocolError(f"frozen JSON SHA-256 mismatch for {name}")
        checked += 1
    if not checked:
        raise ProtocolError("reference manifest binds no JSON files")
    return checked


def _scan(root, pins):
    suites, records, catalogs, manifests, raw_runs, diagnostics = {}, {}, {}, {}, [], []
    for path in documents(root):
        try:
            value = read_json(root / path)
            role = _file_role(path)
            if not isinstance(value, dict):
                if role is not None or path.name.endswith(("catalog.json", "reference-manifest.json")):
                    raise ProtocolError("expected a JSON object")
                continue
            if role is None and path.name.endswith("reference-manifest.json"):
                manifests[path] = _frozen_json(root, path, value)
            elif role is None and (path.name.endswith("catalog.json") or "references" in value):
                catalogs[path] = entries_for_catalog(root, path)
            elif role == "cases" or (role is None and "cases" in value):
                request = probe_request(value)
                for case in request["cases"]:
                    if case["algorithm"] == ALGORITHM and "rejected" not in path.parts:
                        validate_input(case["input"])
                suites[path] = request
            elif ("reference-archives" in path.parts and "suite_sha256" not in value and
                  value.get("kind") == "actual-original-context-archive"):
                _archived_run(value, path, pins)
                raw_runs.append(str(path))
            elif role == "observations" or "suite_sha256" in value or isinstance(value.get("observations"), list):
                digest = value.get("suite_sha256")
                if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                    raise ProtocolError("missing or invalid suite_sha256")
                records[path] = digest
            elif "reference-drafts" in path.parts and "observations" in path.stem:
                diagnostics.append(str(path))
        except (OSError, ValueError) as error:
            raise ProtocolError(f"{path}: {error}") from error
    if not suites:
        raise ProtocolError("no case suites found")
    return suites, records, catalogs, manifests, sorted(raw_runs), sorted(diagnostics)


def audit(root=ROOT, *, on_record=None, additional_pins=()):
    """Inventory the evidence, optionally visiting every validated recording.

    on_record(row, request, evidence, outputs_by_id) runs once per recording,
    including excluded archives. It may raise ProtocolError to reject a record.
    """
    root = Path(root)
    pins = executable_pins(additional_pins)
    suites, records, catalogs, manifests, raw_runs, diagnostics = _scan(root, pins)
    by_hash = defaultdict(list)
    for path, suite in suites.items():
        by_hash[fingerprint(suite)].append(path)

    declared = {}
    record_catalogs = defaultdict(set)
    suite_ids = defaultdict(set)
    archived = archived_catalogs(root, catalogs)
    for catalog, pairs in catalogs.items():
        for entry in pairs:
            suite, record = entry.cases, entry.observations
            suite_ids[entry.suite].add(str(catalog))
            record_catalogs[record].add(catalog)
            if suite not in suites or record not in records:
                raise ProtocolError(f"{catalog}: missing case suite {suite} or observation {record}")
            if suite not in by_hash[records[record]]:
                raise ProtocolError(f"{catalog}: {record} suite_sha256 conflicts with {suite}")
            if record in declared and declared[record] != suite:
                raise ProtocolError(f"{catalog}: conflicting suite for {record}")
            declared[record] = suite

    bound = defaultdict(list)
    editions = Counter()
    executables = {}
    repeats = Counter()
    checkpoints = 0
    observed_domains = Counter()
    versioned_domains = Counter()
    inventory = []
    for path, digest in sorted(records.items()):
        try:
            candidates = by_hash[digest]
            if path in declared:
                candidates = [declared[path]]
            else:
                local = [p for p in candidates if _collection(p) == _collection(path)]
                for named in _named_inputs(path):
                    if named in suites and named not in local:
                        raise ProtocolError(f"suite_sha256 conflicts with named case file {named}")
                # Rejected fixture assembly may retain a run against inputs
                # now kept in the active collection.
                candidates = local or (candidates if "rejected" in path.parts else [])
            if len(candidates) != 1:
                raise ProtocolError("missing or ambiguous case suite for observed suite_sha256")
            suite_path, = candidates
            suite = suites[suite_path]
            record = read_json(root / path)
            outputs = validate_observations(record, suite)
            check_reference_outputs(outputs.items())
            edition = reference_edition(record["reference"], path, suite["cases"], pins)
            excluded = next((name for name in path.parts if name in EXCLUDED), None)
            if record_catalogs[path] and record_catalogs[path] <= archived:
                excluded = "archived-catalog"
            for case in suite["cases"]:
                if case["algorithm"] == ALGORITHM:
                    points = validate_reference_output(outputs[case["id"]], case["input"])
                    if not excluded:
                        checkpoints += len(points)
                        for point in points:
                            for name in DOMAIN_NAMES:
                                if name in point["state"]:
                                    observed_domains[name] += 1
                                    if point["state"][name].get("schema") == f"{name}.v1":
                                        versioned_domains[name] += 1
            bound[suite_path].append(excluded)
            editions[edition] += 1
            executable_sha = record["reference"]["executable_sha256"]
            binary = {"alien-crossfire": "terranx.exe", "classic": "terran.exe"}.get(edition)
            total = executables.setdefault(executable_sha, {
                "executable": binary, "edition": edition, "files": 0, "active_cases": 0, "excluded_cases": 0})
            total["files"] += 1
            total["excluded_cases" if excluded else "active_cases"] += len(outputs)
            repeats[record["repeat"]] += 1
            row = {"record": str(path), "suite": str(suite_path), "edition": edition,
                   "suite_sha256": digest, "executable_sha256": executable_sha,
                   "repeat": record["repeat"], "cases": len(outputs), "excluded": excluded,
                   "catalogs": sorted(str(p) for p in record_catalogs[path]),
                   "archived_catalogs": sorted(str(p) for p in record_catalogs[path] & archived)}
            inventory.append(row)
            if on_record is not None:
                on_record(row, suite, record, outputs)
        except (ValueError, OSError) as error:
            raise ProtocolError(f"{path}: {error}") from error

    families = defaultdict(Counter)
    gaps = []
    case_inventory = []
    for path, suite in sorted(suites.items()):
        # Count each case once per input suite, including when several adapters
        # recorded that same suite. Retained archive copies have their own column.
        scopes = bound[path]
        if set(path.parts) & EXCLUDED or (scopes and None not in scopes):
            status = "excluded"
        elif not scopes:
            status = "unobserved"
        else:
            status = "observed"
        if not scopes:
            gaps.append({"suite": str(path), "cases": len(suite["cases"]), "status": status})
        counts = Counter(case["algorithm"] for case in suite["cases"])
        case_inventory.append({"suite": str(path), "status": status, "algorithms": dict(sorted(counts.items()))})
        for contract, count in counts.items():
            families[domain_for(contract)][status] += count

    return {
        "version": 1, "candidate_executed": False, "case_suites": len(suites),
        "catalogs": {str(path): len(entries) for path, entries in sorted(catalogs.items())},
        "reference_manifest_json_bindings": {str(path): count for path, count in sorted(manifests.items())},
        "observation_files": len(records), "observation_files_by_edition": dict(sorted(editions.items())),
        "executables": dict(sorted(executables.items())),
        "files_by_verified_repeat_count": {str(n): count for n, count in sorted(repeats.items())},
        "duplicate_suite_files": {digest: sorted(map(str, paths)) for digest, paths in sorted(by_hash.items())
                                  if len(paths) > 1},
        "duplicate_catalog_suite_ids": {name: sorted(paths) for name, paths in sorted(suite_ids.items())
                                       if len(paths) > 1},
        "uncataloged_records": [row["record"] for row in inventory if not row["catalogs"]],
        "case_suite_inventory": case_inventory,
        "records": inventory, "unbound_case_suites": gaps, "unbound_archived_runs": raw_runs,
        "unbound_diagnostics": diagnostics,
        "algorithm_families": {family: {key: counts[key] for key in ("observed", "unobserved", "excluded")}
                               for family, counts in sorted(families.items())},
        "state_trace_checkpoints": checkpoints,
        "domains": {name: {"observed_checkpoints": observed_domains[name],
                           "v1_profile_checkpoints": versioned_domains[name],
                           "unobserved_checkpoints": checkpoints - observed_domains[name]}
                    for name in DOMAIN_NAMES},
    }


def markdown(report):
    """Render a concise table of validated evidence and unobserved domains."""
    lines = [f"Audited {report['case_suites']} case suites, {len(report['catalogs'])} catalogs "
             f"and {report['observation_files']} original records. No candidate execution.",
             "", "| Algorithm family | Cases in bound suites | Cases in unbound suites | Excluded cases |",
             "| --- | ---: | ---: | ---: |"]
    for name, row in report["algorithm_families"].items():
        lines.append(f"| {name} | {row['observed']} | {row['unobserved']} | {row['excluded']} |")
    lines.extend(["", "| Executable | SHA-256 | Records | Active recorded cases | Excluded recorded cases |",
                  "| --- | --- | ---: | ---: | ---: |"])
    for digest, row in report["executables"].items():
        lines.append(f"| {row['executable'] or 'Other pinned executable'} | {digest} | {row['files']} "
                     f"| {row['active_cases']} | {row['excluded_cases']} |")
    lines.extend(["", "| Verified repeats | Records |", "| ---: | ---: |"])
    for repeat, files in report["files_by_verified_repeat_count"].items():
        lines.append(f"| {repeat} | {files} |")
    lines.extend(["", f"{len(report['duplicate_suite_files'])} suite hashes appear in multiple input files. "
                  f"{len(report['duplicate_catalog_suite_ids'])} suite IDs appear in multiple catalogs. "
                  f"{len(report['uncataloged_records'])} bound recordings are outside catalogs. "
                  "The JSON inventory lists their paths."])
    lines.extend(["", "| State domain | With payload | With full v1 profile | Without payload |",
                  "| --- | ---: | ---: | ---: |"])
    for name, row in report["domains"].items():
        lines.append(f"| {name} | {row['observed_checkpoints']} | {row['v1_profile_checkpoints']} "
                     f"| {row['unobserved_checkpoints']} |")
    if report["unbound_case_suites"]:
        lines.extend(["", "| Suite without a bound record | Cases | Status |", "| --- | ---: | --- |"])
        for row in report["unbound_case_suites"]:
            lines.append(f"| {row['suite']} | {row['cases']} | {row['status']} |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="behavior-tests directory")
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    parser.add_argument("--pin-executable", action="append", default=[], metavar="SHA256",
                        help="include an additional explicitly pinned original executable")
    args = parser.parse_args(argv)
    try:
        report = audit(args.root, additional_pins=args.pin_executable)
    except (ValueError, OSError) as error:
        print(f"Trace audit failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2) if args.format == "json" else markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
