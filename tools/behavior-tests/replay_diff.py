#!/usr/bin/env python3
"""Replay cataloged original observations or inspect full-suite compare/audit reports.

Domains are algorithm namespaces. Counts are per catalog entry and selected case.
The witness limit applies across all suites for each algorithm. Prefer mismatches,
then errors, then unsupported cases, choosing the smallest recorded input first.
Saved compare reports bind inputs and reference-producer identity. Their format
does not include a digest of the original output bytes or establish build freshness.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

import compare
from domain_adapters import DOMAIN_ADAPTERS
import glsmac
from economy.headless import ALGORITHM as BASE_SQUARE
from economy.worker_resources_contract import ALGORITHM as LAND_WORKER
from protocol import ProtocolError, canonical, fingerprint
from trace_catalog import archived_catalogs, catalog_entries, domain_for, validated_pair


ROOT = Path(__file__).resolve().parent
STATUSES = ("matched", "mismatched", "unsupported", "errors")
REPORT_SCHEMA = "game.replay_diff.v1"
ECONOMY_ADAPTERS = {BASE_SQUARE: "economy/headless.py", LAND_WORKER: "economy/worker_resources_headless.py"}
PRIORITY = {"mismatched": 0, "errors": 1, "unsupported": 2}


def counts():
    return dict.fromkeys(STATUSES, 0)


def comparisons(document, *, allow_projection=False):
    """Unwrap reports produced by compare.py and the suite audit runners."""
    if not isinstance(document, dict) or type(document.get("version")) is not int or document["version"] != 1:
        raise ProtocolError("invalid parity report version")
    if "suite_sha256" in document:
        return [document]
    rows = document.get("results")
    if not isinstance(rows, list) or not rows:
        raise ProtocolError("expected full-suite parity report results")
    if any(not isinstance(row, dict) or row.get("candidate_executed") is not True
           or not isinstance(row.get("comparison"), dict) for row in rows):
        raise ProtocolError("report lacks an executed comparison")
    if not allow_projection and any("source_suite_sha256" in row or "selected_case_ids" in row for row in rows):
        raise ProtocolError("inspection requires full-suite parity reports")
    totals = counts()
    for row in rows:
        result = row["comparison"]
        results = result.get("results")
        if not isinstance(results, list):
            raise ProtocolError("comparison requires per-case results")
        if ("observations_validated" in row and row["observations_validated"] is not True
                or "cases" in row and (type(row["cases"]) is not int or row["cases"] != len(results))):
            raise ProtocolError("audit row disagrees with its comparison")
        for case in results:
            if not isinstance(case, dict) or case.get("status") not in STATUSES:
                raise ProtocolError("invalid audit comparison status")
            totals[case["status"]] += 1
    if "summary" in document:
        expected = dict(totals, reference_cases=sum(totals.values()), candidate_executed=True)
        summary = document["summary"]
        if not isinstance(summary, dict) or any(canonical(summary.get(k)) != canonical(v) for k, v in expected.items()):
            raise ProtocolError("audit summary disagrees with its comparisons")
    return [row["comparison"] for row in rows]


def checked_results(report, target, *, live_dispatch=False):
    """Reject partial, internally inconsistent, or foreign-target comparisons."""
    candidate = report.get("candidate")
    targets = {"wasm": ("wasm", "wasm-gse"), "native": ("native",)}[target]
    adapter_only = live_dispatch and isinstance(candidate, dict) and candidate.get("kind") == "adapter"
    if (type(report.get("version")) is not int or report["version"] != 1
            or not isinstance(candidate, dict) or (candidate.get("kind") != "candidate" and not adapter_only)
            or not isinstance(candidate.get("name"), str) or not candidate["name"]
            or ("candidate_executed" in candidate and type(candidate["candidate_executed"]) is not bool)):
        raise ProtocolError("invalid candidate comparison metadata")
    # Some adapters short-circuit entirely if every input is unsupported.
    # Only the live dispatcher can establish the requested target in that case.
    skipped = adapter_only or candidate.get("candidate_executed") is False
    if candidate.get("target") not in targets and not (live_dispatch and skipped and "target" not in candidate):
        raise ProtocolError(f"expected comparison for candidate target {target}")
    rows = report.get("results")
    if not isinstance(rows, list) or not rows:
        raise ProtocolError("comparison requires per-case results")
    by_id = {}
    actual_counts = counts()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise ProtocolError("invalid comparison result")
        case_id, status = row["id"], row.get("status")
        if case_id in by_id or status not in STATUSES:
            raise ProtocolError(f"duplicate result ID or invalid comparison status for {case_id}")
        fields = {"id", "status"}
        if status in ("matched", "mismatched") and skipped:
            raise ProtocolError(f"agreement or mismatch without candidate execution: {case_id}")
        if status == "mismatched":
            fields.add("differences")
            delta = row.get("differences")
            if not isinstance(delta, list) or not delta:
                raise ProtocolError(f"missing mismatch detail for {case_id}")
            for d in delta:
                if not isinstance(d, dict) or not isinstance(d.get("path"), str):
                    raise ProtocolError(f"invalid mismatch detail for {case_id}")
                sides = d.keys() - {"path"}
                if not (sides == {"expected", "actual"} and canonical(d["expected"]) != canonical(d["actual"])
                        or sides == {"expected_missing", "actual"} and d["expected_missing"] is True
                        or sides == {"expected", "actual_missing"} and d["actual_missing"] is True):
                    raise ProtocolError(f"invalid mismatch values for {case_id}")
        elif status != "matched":
            fields.add("reason")
            if not isinstance(row.get("reason"), str) or not row["reason"]:
                raise ProtocolError(f"missing {status} reason for {case_id}")
        if set(row) != fields:
            raise ProtocolError(f"unexpected fields for {status} case {case_id}")
        by_id[case_id] = row
        actual_counts[status] += 1
    if canonical(report.get("summary")) != canonical(actual_counts):
        raise ProtocolError("comparison summary disagrees with case statuses")
    return by_id


def report_key(suite_hash, reference):
    return suite_hash, canonical(reference)


def load_reports(paths, target):
    reports = {}
    for path in paths:
        for report in comparisons(compare.read_json(path)):
            compare.validate_reference_metadata(report.get("reference"))
            digest = report.get("suite_sha256")
            if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise ProtocolError(f"{path}: invalid comparison suite SHA-256")
            key = report_key(digest, report["reference"])
            if key in reports:
                raise ProtocolError(f"{path}: duplicate comparison for suite and reference")
            reports[key] = checked_results(report, target), report["candidate"]
    return reports


def run_campaign(root, entry, request, evidence, target, timeout):
    """Use the existing application runner's suite-specific WASM dispatch."""
    if root != ROOT:
        raise ProtocolError("application campaign requires its repository catalog and runner")
    directory = entry.catalog.parent
    args = [sys.executable, str(ROOT / directory / "run.py"), "--suite", entry.suite,
            "--jobs", "1", "--timeout", str(timeout)]
    if entry.catalog == Path("ui/pending-catalog.json"):
        args.append("--pending")
    # Domain selections can span a subset of a mixed suite.
    if len(request["cases"]) != len(compare.read_json(root / entry.cases)["cases"]):
        for case in request["cases"]:
            args.extend(["--case", case["id"]])
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "comparison.json"
        process = subprocess.run(args + ["--report", str(path)], capture_output=True, text=True,
                                 timeout=timeout + 5)
        if not path.is_file() or process.returncode not in (0, 1, 2):
            raise ProtocolError(f"{directory} runner exited {process.returncode}: {process.stderr[-1000:]}")
        reports = comparisons(compare.read_json(path), allow_projection=True)
    if (len(reports) != 1 or reports[0].get("suite_sha256") != evidence["suite_sha256"]
            or reports[0].get("reference") != evidence["reference"]):
        raise ProtocolError("campaign comparison belongs to different inputs or reference")
    return checked_results(reports[0], target, live_dispatch=True), reports[0]["candidate"]


def run_candidate(root, entry, request, evidence, target, timeout):
    if entry.catalog in {Path("ui/catalog.json"), Path("ui/pending-catalog.json")}:
        if target == "native":
            return {c["id"]: {"status": "unsupported", "reason": "This UI suite has a WASM replay adapter only."}
                    for c in request["cases"]}, []
        rows, metadata = run_campaign(root, entry, request, evidence, target, timeout)
        return rows, [metadata]

    # The same contract can appear in another edition or catalog. Isolate
    # adapters so one runtime failure cannot hide results from other contracts.
    routes = {}
    for case in request["cases"]:
        algorithm = case["algorithm"]
        if target == "wasm" and algorithm in ECONOMY_ADAPTERS:
            route = (ECONOMY_ADAPTERS[algorithm], "--jobs", "1")
            known = True
        elif algorithm in DOMAIN_ADAPTERS:
            route = (DOMAIN_ADAPTERS[algorithm], "--target", target)
            known = True
        else:
            route = ("glsmac.py", "--target", target)
            known = algorithm in glsmac.ALGORITHMS
        key = (route, known)
        routes.setdefault(key, []).append(case["id"])
    rows, candidates = {}, []
    for (route, _), ids in routes.items():
        subset, source = (request, evidence) if len(routes) == 1 else compare.select_cases(request, evidence, ids)
        command = shlex.join([sys.executable, str(ROOT / route[0]), *route[1:]])
        try:
            candidate = compare.run_probe(command, subset, timeout)
            report = compare.compare(subset, source, candidate)
            if route[0] == "glsmac.py" and report["summary"]["unsupported"] == len(ids):
                # glsmac.py skips run_cases when it recognizes no inputs.
                report["candidate"] = dict(report["candidate"], candidate_executed=False)
            rows.update(checked_results(report, target, live_dispatch=True))
            candidates.append(report["candidate"])
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            rows.update({ident: {"status": "errors", "reason": str(error)} for ident in ids})
    return rows, candidates


def witness_key(witness):
    return (PRIORITY[witness["status"]], witness["input_bytes"], witness["catalog"], witness["suite"], witness["id"])


def keep_witness(witnesses, item, limit):
    witnesses.append(item)
    witnesses.sort(key=witness_key)
    del witnesses[limit:]


def short_value(value):
    text = canonical(value)
    return value if len(text) <= 300 else {"json_prefix": text[:300], "json_length": len(text)}


def bind_outputs(evidence, rows):
    outputs = {r["id"]: r["output"] for r in evidence["observations"]}
    if rows.keys() != outputs.keys():
        raise ProtocolError("comparison case IDs differ from recorded suite")
    return fingerprint(outputs)


def track_binding(seen, key, output_hash):
    if key in seen and seen[key] != output_hash:
        raise ProtocolError("ambiguous parity report: input and producer identify conflicting original outputs")
    seen[key] = output_hash


def suite_result(root, entry, mode, domains, target, timeout, reports, limit, archived, additional_pins):
    request, evidence = validated_pair(root, entry, additional_pins=additional_pins)
    key = report_key(evidence["suite_sha256"], evidence["reference"])
    selected = [c for c in request["cases"] if not domains or domain_for(c["algorithm"]) in domains]
    rows = None
    candidates = []
    output_hash = None
    if mode == "inspect" and key in reports:
        rows, candidate = reports[key]
        output_hash = bind_outputs(evidence, rows)
        if archived or not selected:
            rows = None
        else:
            candidates.append(candidate)
    if selected and mode == "replay" and not archived:
        if len(selected) != len(request["cases"]):
            request, evidence = compare.select_cases(request, evidence, [c["id"] for c in selected])
        try:
            rows, candidates = run_candidate(root, entry, request, evidence, target, timeout)
            if rows.keys() != {c["id"] for c in selected}:
                raise ProtocolError("candidate runner returned incomplete results")
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            rows = {c["id"]: {"status": "errors", "reason": str(error)} for c in selected}

    groups = {}
    witnesses = {}
    for case in selected:
        algorithm = case["algorithm"]
        if algorithm not in groups:
            groups[algorithm] = dict(domain=domain_for(algorithm), catalog=str(entry.catalog), suite=entry.suite,
                                     algorithm=algorithm, suite_sha256=key[0],
                                     executable_sha256=evidence["reference"]["executable_sha256"],
                                     reference_cases=0, archived_cases=0, **counts())
        group = groups[algorithm]
        group["reference_cases"] += 1
        if archived:
            group["archived_cases"] += 1
        if rows is None:
            continue
        row = rows[case["id"]]
        status = row["status"]
        group[status] += 1
        if status != "matched" and limit:
            witness = dict(id=case["id"], catalog=str(entry.catalog), suite=entry.suite,
                           cases=str(entry.cases), observations=str(entry.observations), status=status,
                           input_bytes=len(canonical(case["input"])))
            if status == "mismatched":
                witness["first_difference"] = {k: short_value(v) for k, v in row["differences"][0].items()}
            else:
                witness["reason"] = row["reason"][:500]
            keep_witness(witnesses.setdefault(algorithm, []), witness, limit)
    return key, output_hash, groups.values(), witnesses, candidates


def triage(root, *, mode="replay", catalogs=None, suites=(), domains=(), target="native", jobs=2,
           timeout=60, parity_reports=(), witness_limit=3, additional_pins=()):
    if mode not in ("replay", "inspect", "validate-only", "inventory") or target not in ("native", "wasm"):
        raise ProtocolError("invalid replay mode or target")
    if bool(parity_reports) != (mode == "inspect"):
        raise ProtocolError("inspection requires parity reports")
    root = Path(root).resolve()
    entries = catalog_entries(root, catalogs)
    suites, domains = set(suites), set(domains)
    unknown = suites - {e.suite for e in entries}
    if unknown:
        raise ProtocolError(f"unknown reference suites: {sorted(unknown)}")
    selected = [e for e in entries if not suites or e.suite in suites]
    archived = archived_catalogs(root)
    if not 1 <= jobs <= 4 or not 0 < timeout <= 300 or not 0 <= witness_limit <= 20:
        raise ProtocolError("require 1..4 jobs, timeout (0, 300] and 0..20 witnesses")
    reports = load_reports(parity_reports, target)
    groups, candidates, witnesses = [], [], {}
    seen = {}

    def process(entry):
        return suite_result(root, entry, mode, domains, target, timeout, reports, witness_limit,
                           entry.catalog in archived, additional_pins)

    # Validation and inventory stream one decoded suite at a time. Only live
    # candidate work benefits from overlapping external processes.
    with (ThreadPoolExecutor(max_workers=jobs) if mode == "replay" else nullcontext()) as pool:
        results = pool.map(process, selected) if pool else map(process, selected)
        for entry, (key, output_hash, rows, samples, implementations) in zip(selected, results):
            track_binding(seen, key, output_hash)
            groups.extend(rows)
            for implementation in implementations:
                candidates.append(dict(catalog=str(entry.catalog), suite=entry.suite, implementation=implementation))
            for algorithm, items in samples.items():
                for item in items:
                    keep_witness(witnesses.setdefault(algorithm, []), item, witness_limit)
    if mode == "inspect" and not (seen.keys() & reports.keys()):
        raise ProtocolError("no supplied parity report binds a selected suite and its reference metadata")
    if reports and (suites or catalogs):
        # Even with a filter, a report can refer to another catalog or to an
        # ambiguous recording that shares the selected suite and producer.
        already_checked = set(selected)
        for entry in catalog_entries(root):
            if entry in already_checked:
                continue
            _, evidence = validated_pair(root, entry, additional_pins=additional_pins)
            key = report_key(evidence["suite_sha256"], evidence["reference"])
            if key in reports:
                track_binding(seen, key, bind_outputs(evidence, reports[key][0]))
    if reports.keys() - seen.keys():
        raise ProtocolError("supplied parity report contains an unbound suite or reference")
    unknown = domains - {g["domain"] for g in groups}
    if unknown:
        raise ProtocolError(f"no selected cases for domains: {sorted(unknown)}")
    groups.sort(key=lambda g: (g["domain"], g["catalog"], g["suite"], g["algorithm"]))
    summary = {k: sum(g[k] for g in groups) for k in ("reference_cases", "archived_cases", *STATUSES)}
    summary["uncompared"] = summary["reference_cases"] - sum(summary[s] for s in STATUSES)
    return dict(version=1, schema=REPORT_SCHEMA, mode=mode, target=target, summary=summary, groups=groups,
                replay_attempted=mode == "replay" and any(summary[s] for s in STATUSES),
                candidate_executed=mode == "replay" and any(
                    c["implementation"].get("kind") == "candidate" and c["implementation"].get("candidate_executed", True)
                    for c in candidates),
                candidates=candidates, witnesses=witnesses)


def markdown(report):
    summary = report["summary"]
    lines = ["# Differential replay triage", f"<!-- {REPORT_SCHEMA} -->", "",
             f"Mode: {report['mode']}. Target: {report['target']}. "
             f"{summary['reference_cases']} cataloged cases, {summary['uncompared']} uncompared "
             f"(including {summary['archived_cases']} archived for static integrity checks).", "",
             "| Domain | Catalog | Suite | Algorithm | Cases | Archived | Matched | Mismatched | Unsupported | Errors |",
             "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in report["groups"]:
        lines.append("| " + " | ".join(str(row[k]) for k in
            ("domain", "catalog", "suite", "algorithm", "reference_cases", "archived_cases", *STATUSES)) + " |")
    lines.append("| **Total** | | | | " + " | ".join(str(summary[k]) for k in ("reference_cases", "archived_cases", *STATUSES)) + " |")
    if report["witnesses"]:
        lines.extend(["", "## Gap witnesses", ""])
    for algorithm, samples in sorted(report["witnesses"].items()):
        for item in samples:
            detail = item.get("reason") or canonical(item["first_difference"])
            lines.append(f"- `{algorithm}` {item['status']} in `{item['catalog']}`, "
                         f"`{item['suite']}/{item['id']}` ({item['input_bytes']} input bytes): {detail}")
    return "\n".join(lines)


def save_report(path, text):
    """Atomically publish a new report or replace a previously generated report."""
    path.parent.mkdir(parents=True, exist_ok=True)
    replace = path.exists()
    if path.is_symlink() or replace and not path.is_file():
        raise ProtocolError(f"invalid report destination: {path}")
    if replace:
        with path.open(encoding="utf-8") as previous:
            header = previous.read(96)
            if not header.startswith(f"# Differential replay triage\n<!-- {REPORT_SCHEMA} -->\n"):
                previous.seek(0)
                try:
                    value = json.load(previous)
                except ValueError:
                    value = None
                if not isinstance(value, dict) or value.get("schema") != REPORT_SCHEMA:
                    raise ProtocolError(f"report destination contains an unrelated file: {path}")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as stream:
        temporary = Path(stream.name)
        try:
            stream.write(text + "\n")
            stream.flush()
            if replace:
                temporary.replace(path)
            else:
                os.link(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--catalog", action="append", type=Path, help="catalog relative to --root, or absolute path")
    parser.add_argument("--domain", action="append", default=[], help="algorithm namespace")
    parser.add_argument("--suite", action="append", default=[])
    parser.add_argument("--pin-executable", action="append", default=[], metavar="SHA256")
    parser.add_argument("--target", choices=("native", "wasm"), default="native")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validate-only", action="store_true")
    mode.add_argument("--dry-run-inventory", action="store_true")
    mode.add_argument("--parity-report", type=Path, action="append", default=[], help="inspect a full-suite comparison or audit")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--witness-limit", type=int, default=3, help="max witnesses per algorithm across suites")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--report", type=Path, help="write the selected format to this file (default stdout)")
    args = parser.parse_args(argv)
    selected_mode = ("validate-only" if args.validate_only else "inventory" if args.dry_run_inventory
                     else "inspect" if args.parity_report else "replay")
    try:
        if args.report and args.report.resolve() in {p.resolve() for p in args.parity_report}:
            raise ProtocolError("report destination would overwrite a supplied parity report")
        # Accept the repository-relative CLI spelling used by audit.py as well.
        catalogs = [p.resolve() if p.is_file() else p for p in args.catalog] if args.catalog else None
        report = triage(args.root, mode=selected_mode, catalogs=catalogs, domains=args.domain,
                        suites=args.suite, target=args.target, jobs=args.jobs, timeout=args.timeout,
                        parity_reports=args.parity_report, witness_limit=args.witness_limit, additional_pins=args.pin_executable)
        output = markdown(report) if args.format == "markdown" else json.dumps(report, indent=2, sort_keys=True)
        if args.report:
            save_report(args.report, output)
        else:
            print(output)
        summary = report["summary"]
        if summary["errors"]:
            return 2
        return int(bool(summary["mismatched"] or summary["unsupported"] or
                        (selected_mode == "inspect" and summary["uncompared"] > summary["archived_cases"])))
    except (ValueError, OSError) as error:
        print(f"Replay triage failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
