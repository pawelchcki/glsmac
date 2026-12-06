#!/usr/bin/env python3
"""Inspect trace evidence, compare runs, and query recorded contracts."""

import argparse
from collections import Counter
from importlib import import_module
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
COMMANDS = {
    "audit": ("trace_audit", "Check original recording integrity and inventory evidence."),
    "invariants": ("trace_invariants", "Check reference schemas and shared Classic/SMAX inputs."),
    "coverage": ("trace_coverage_report", "Report evidence and candidate adapter coverage."),
    "replay-diff": ("replay_diff", "Replay, inspect, or validate cataloged suites."),
    "state-diff": ("state_trace.profiles.diff_explainer", "Explain the first divergent state checkpoint."),
}


def _registration(root, catalogs):
    from trace_catalog import catalog_entries

    if not catalogs:
        raise ValueError("no reference catalogs discovered")
    entries = catalog_entries(root, catalogs)
    if not entries:
        raise ValueError("no registered reference suites")

    # The shared root collections have an exact-once registration contract.
    # Other collections may keep loose records and share catalog bindings.
    root_ids = Counter(e.suite for e in entries if e.cases.parent == Path("cases"))
    for suite, count in root_ids.items():
        if count > 1:
            raise ValueError(f"root suite ID {suite} registered {count} times")
    for directory, attribute in (("cases", "cases"), ("observations", "observations")):
        bindings = Counter(getattr(entry, attribute) for entry in entries)
        for path in sorted((root / directory).glob("*.json")):
            relative = path.relative_to(root)
            if bindings[relative] != 1:
                raise ValueError(f"{relative} registered {bindings[relative]} times (expected once)")
    return f"{len(catalogs)} catalogs, {len(entries)} registered reference suites"


def _bridge(inventory):
    from state_trace.profiles.coverage_bridge import reviewed_scopes
    from state_trace.schema import ALGORITHM, DOMAIN_NAMES, REQUIRED_STATE_FIELDS

    routes = reviewed_scopes()
    algorithms = {a for suite in inventory["case_suite_inventory"] for a in suite["algorithms"]} - {ALGORITHM}
    unmapped = sorted(a for a in algorithms if not routes.get(a))
    if unmapped:
        sample = ", ".join(unmapped[:5])
        more = " (full list in state_trace/profiles/coverage_bridge.py --format json)" if len(unmapped) > 5 else ""
        raise ValueError(f"{len(unmapped)} unmapped contracts: {sample}{more}")
    core = {"core." + field for field in REQUIRED_STATE_FIELDS}
    for algorithm in sorted(algorithms):
        for scope in routes[algorithm]:
            if scope not in DOMAIN_NAMES and scope not in core and not scope.startswith("extension."):
                raise ValueError(f"{algorithm} has unknown scope {scope}")
    return f"{len(algorithms)} standalone contracts mapped"


def doctor(root):
    """Check catalog bindings, integrity, reviewed mappings, and declared schema variants in one audit."""
    from protocol import ProtocolError
    import trace_audit
    from trace_invariants import contract_shape, SCHEMA_SOURCES, WIRE_TYPE

    shapes = {}
    mismatches = 0
    first_issue = None

    def observe(row, suite, evidence, outputs):
        nonlocal first_issue, mismatches
        for case in suite["cases"]:
            ident, algorithm = case["id"], case["algorithm"]
            output = outputs[ident]
            raw = tuple(sorted((k, WIRE_TYPE[type(v)]) for k, v in output.items()))
            try:
                shape = (contract_shape(algorithm, case["input"], output, raw, row["edition"])
                         if algorithm in SCHEMA_SOURCES else raw)
                expected, source, source_id = shapes.setdefault(algorithm, (shape, row["record"], ident))
                if shape != expected:
                    raise ProtocolError(f"fields or types differ from {source} / {source_id}")
            except ProtocolError as error:
                mismatches += 1
                if first_issue is None:
                    first_issue = f"{algorithm} in {row['record']} / {ident}: {error}"

    root = Path(root)
    try:
        inventory = trace_audit.audit(root, on_record=observe)
        if not inventory["records"]:
            raise ValueError("no repeat-bound reference records")
    except (OSError, ValueError) as error:
        print(f"FAIL  Catalog or record integrity: {error}", file=sys.stderr)
        return 1
    print(f"OK    Record integrity: {len(inventory['records'])} repeat-bound records")
    passed = True
    for name, check, args in (
        ("Catalog registration", _registration, (root, inventory["catalogs"])),
        ("Coverage bridge", _bridge, (inventory,)),
    ):
        try:
            print(f"OK    {name}: {check(*args)}")
        except (OSError, ValueError) as error:
            print(f"FAIL  {name}: {error}", file=sys.stderr)
            passed = False
    if mismatches:
        print(f"FAIL  Schema invariants: {mismatches} violations; first: {first_issue}", file=sys.stderr)
        passed = False
    else:
        print(f"OK    Schema invariants: {len(shapes)} recorded contracts")
    return int(not passed)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    # Forward the complete argument tail, including --help, to its owning parser.
    if argv and argv[0] in COMMANDS:
        module, _ = COMMANDS[argv[0]]
        # Existing parsers derive their usage line from argv[0].
        program = sys.argv[0]
        try:
            sys.argv[0] = f"{program} {argv[0]}"
            return import_module(module).main(argv[1:])
        finally:
            sys.argv[0] = program

    from contract_registry import build_registry, EDITION_ALIASES, query, render

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for name, (_, description) in COMMANDS.items():
        commands.add_parser(name, help=description)
    registry = commands.add_parser("registry", help="Query observed contract schemas and adapter status.")
    registry.add_argument("--root", type=Path, default=ROOT, help="behavior-tests evidence directory")
    registry.add_argument("--domain", help="algorithm namespace, such as economy")
    registry.add_argument("--edition", type=str.lower, choices=EDITION_ALIASES,
                          help="recorded edition or 'paired' for shared Classic/SMAX inputs")
    registry.add_argument("--only-unimplemented", action="store_true", help="require original-only status")
    registry.add_argument("--only-with-heldout", action="store_true", help="require held-out observations")
    registry.add_argument("--format", choices=("json", "markdown", "text"), default="text")
    health = commands.add_parser("doctor", help="Check catalog registration, integrity, mappings and schemas.",
                                 description="Validate the evidence in one asset-free scan. The schema check uses "
                                 "the invariants tool's declared variants. The registry lists every observed layout.")
    health.add_argument("--root", type=Path, default=ROOT, help="behavior-tests evidence directory")
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return doctor(args.root)

    try:
        report = query(build_registry(args.root), domain=args.domain, edition=args.edition,
                       only_unimplemented=args.only_unimplemented, only_with_heldout=args.only_with_heldout)
        document = render(report, args.format)
    except (OSError, ValueError) as error:
        print(f"Registry failed: {error}", file=sys.stderr)
        return 2
    print(document)
    return 0


if __name__ == "__main__":
    try:
        status = main()
        sys.stdout.flush()
    except BrokenPipeError:
        # A reader such as head has finished. Avoid a second flush at interpreter exit.
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        status = 0
    sys.exit(status)
