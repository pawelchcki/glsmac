"""Discover recorded contracts from repeat-bound original observations, without game assets.

build_registry() takes a snapshot. query() selects whole contracts from that snapshot.
Case counts use distinct protocol case hashes, while observation counts use one row
per recording. Only active evidence contributes to availability and candidate schemas.
The output schema is an exact observed combination of top-level names and Python
types. It does not specify the values, contents of containers or case-specific rules.
"""
from collections import Counter, defaultdict
from functools import lru_cache
import json
import math
from pathlib import Path
import re

from compare import read_json
from protocol import ProtocolError, fingerprint
from trace_audit import ROOT, audit
from trace_catalog import check_reference_outputs, domain_for, entries_for_catalog
from trace_coverage_report import ADAPTERS


EDITION_ALIASES = {
    "classic": "classic", "terran.exe": "classic",
    "alien-crossfire": "alien-crossfire", "smax": "alien-crossfire", "terranx.exe": "alien-crossfire",
    "paired": "paired",
}
# Use explicit held-out or blind-validation designations. Ordinary game settings
# such as blind research are not declarations that a fixture was held out.
_HELDOUT = re.compile(r"(?:^|[^a-z0-9])(?:held[-_ ]?out|blind[-_ ](?:validation|test))(?:$|[^a-z0-9])", re.I)


def _marked(label):
    return isinstance(label, str) and _HELDOUT.search(label) is not None


def _layout(value):
    return tuple(sorted((key, type(item).__name__) for key, item in value.items()))


class _Schemas:
    def __init__(self):
        self.input_types = defaultdict(set)
        self.layouts = Counter()

    def add(self, inputs, output):
        for key, item in inputs.items():
            self.input_types[key].add(type(item).__name__)
        self.layouts[_layout(output)] += 1

    def inputs(self):
        return {key: sorted(types) for key, types in sorted(self.input_types.items())}

    def variants(self):
        return [{"fields": dict(fields), "observations": count} for fields, count in sorted(self.layouts.items())]


class _Contract:
    def __init__(self):
        self.case_hashes = set()
        self.edition_inputs = defaultdict(set)
        self.excluded_editions = set()
        self.catalogs = set()
        self.archived_catalogs = set()
        self.heldout_suites = set()
        self.active = _Schemas()
        self.excluded = _Schemas()

    def row(self, algorithm):
        edition_inputs = self.edition_inputs
        shared = len(edition_inputs.get("classic", set()) & edition_inputs.get("alien-crossfire", set()))
        return {
            "domain": domain_for(algorithm), "catalogs": sorted(self.catalogs),
            "archived_catalogs": sorted(self.archived_catalogs),
            "case_count": len(self.case_hashes), "observation_count": self.active.layouts.total(),
            "excluded_observation_count": self.excluded.layouts.total(),
            "input_fields": self.active.inputs(), "output_variants": self.active.variants(),
            "excluded_input_fields": self.excluded.inputs(), "excluded_output_variants": self.excluded.variants(),
            "editions": sorted(edition_inputs), "excluded_editions": sorted(self.excluded_editions),
            "paired": bool(shared), "shared_inputs": shared,
            "heldout": bool(self.heldout_suites), "heldout_suites": sorted(self.heldout_suites),
            "status": "implemented" if algorithm in ADAPTERS else "original-only",
            "candidate_adapter": ADAPTERS.get(algorithm),
        }


class RegistryBuilder:
    """Collect a registry alongside other visitors of trace_audit.audit()."""

    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.contracts = defaultdict(_Contract)
        self._suite_holdouts = {}
        self._catalog_holdouts = {}

    def _heldout_algorithms(self, row, cases):
        suite = row["suite"]
        for catalog in set(row["catalogs"]) - set(row["archived_catalogs"]):
            if _marked(catalog):
                return {case["algorithm"] for case in cases}
            if catalog not in self._catalog_holdouts:
                self._catalog_holdouts[catalog] = {
                    (str(entry.cases), str(entry.observations))
                    for entry in entries_for_catalog(self.root, Path(catalog)) if _marked(entry.suite)
                }
            if (suite, row["record"]) in self._catalog_holdouts[catalog]:
                return {case["algorithm"] for case in cases}

        if suite not in self._suite_holdouts:
            # Audit passes the annotation-free wire request. Read suite and case
            # labels separately to include declarations outside filenames.
            annotated = read_json(self.root / suite)
            whole_suite = any(_marked(value) for value in (suite, annotated.get("name"), annotated.get("description")))
            heldout = set()
            for case in annotated["cases"]:
                # ui/road-network-contract.md identifies only the forest case.
                forest_case = (suite == "ui/cases/road-network.json" and
                               case["id"] == "road-network-forest-roads" and case["algorithm"] == "game.road_network.v1")
                if whole_suite or forest_case or _marked(case["id"]) or _marked(case.get("description")):
                    heldout.add(case["algorithm"])
            self._suite_holdouts[suite] = heldout
        return self._suite_holdouts[suite]

    def observe(self, row, request, evidence, outputs):
        cases = request["cases"]
        heldout = self._heldout_algorithms(row, cases) if not row["excluded"] else set()
        hashes = {item["id"]: item["case_sha256"] for item in evidence["observations"]}
        for case in cases:
            algorithm, ident, inputs = case["algorithm"], case["id"], case["input"]
            contract = self.contracts[algorithm]
            contract.catalogs.update(row["catalogs"])
            contract.archived_catalogs.update(row["archived_catalogs"])
            if row["excluded"]:
                contract.excluded_editions.add(row["edition"])
                contract.excluded.add(inputs, outputs[ident])
                continue
            contract.active.add(inputs, outputs[ident])
            contract.case_hashes.add(hashes[ident])
            contract.edition_inputs[row["edition"]].add(fingerprint(inputs))
            if algorithm in heldout:
                contract.heldout_suites.add(row["suite"])

    def report(self):
        return _report({name: contract.row(name) for name, contract in sorted(self.contracts.items())})


def _report(contracts):
    rows = contracts.values()
    summary = {key: sum(row[key] for row in rows) for key in ("case_count", "observation_count", "excluded_observation_count")}
    summary.update(contract_count=len(contracts), implemented_count=sum(row["status"] == "implemented" for row in rows),
                   heldout_count=sum(row["heldout"] for row in rows), paired_count=sum(row["paired"] for row in rows))
    return {"version": 1, "candidate_executed": False, "summary": summary, "contracts": contracts}


def build_registry(root=ROOT):
    """Audit the corpus, including bound uncataloged recordings and excluded evidence."""
    builder = RegistryBuilder(root)
    audit(root, on_record=builder.observe)
    return builder.report()


def query(registry, *, domain=None, edition=None, only_unimplemented=False, only_with_heldout=False):
    """Filter whole contracts by namespace, active edition, adapter and held-out availability.

    'paired' selects contracts with at least one identical input in both editions.
    All returned counts still describe the entire contract, across both editions.
    A combined edition and held-out filter selects contracts meeting both criteria.
    Their held-out samples may come from any active edition.
    """
    if edition is not None:
        try:
            edition = EDITION_ALIASES[edition.lower()]
        except (AttributeError, KeyError) as error:
            raise ProtocolError(f"unknown edition {edition!r}; choose from {', '.join(EDITION_ALIASES)}") from error
    selected = {}
    for algorithm, row in registry["contracts"].items():
        if domain is not None and row["domain"] != domain:
            continue
        if edition == "paired" and not row["paired"]:
            continue
        if edition not in (None, "paired") and edition not in row["editions"]:
            continue
        if (only_unimplemented and row["status"] != "original-only") or (only_with_heldout and not row["heldout"]):
            continue
        selected[algorithm] = row
    return _report(selected)


@lru_cache(maxsize=1)
def _default_registry():
    return build_registry()


def _validate_json(value):
    kind = type(value)
    if kind is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ProtocolError("output object keys must be strings")
            _validate_json(item)
    elif kind is list:
        for item in value:
            _validate_json(item)
    elif kind is float:
        if not math.isfinite(value):
            raise ProtocolError("output numbers must be finite")
    elif kind not in (int, str, bool, type(None)):
        raise ProtocolError(f"invalid output JSON type: {kind.__name__}")


def validate_candidate_response(algorithm, output, *, registry=None):
    """Return None if the output matches an active layout; raise ProtocolError otherwise.

    Without a supplied registry the first call builds a process-local snapshot.
    Pass build_registry(root) to use another corpus or refresh after editing evidence.
    """
    if registry is None:
        registry = _default_registry()
    if not isinstance(algorithm, str) or algorithm not in registry["contracts"]:
        raise ProtocolError(f"unknown algorithm {algorithm!r}")
    variants = registry["contracts"][algorithm]["output_variants"]
    if not variants:
        raise ProtocolError(f"{algorithm}: no active recorded output schema")
    if type(output) is not dict:
        raise ProtocolError(f"{algorithm}: expected an output object")
    try:
        _validate_json(output)
    except RecursionError as error:
        raise ProtocolError(f"{algorithm}: output is cyclic or too deeply nested") from error
    check_reference_outputs([(algorithm, output)])
    actual = dict(_layout(output))
    expected = [variant["fields"] for variant in variants]
    if actual not in expected:
        raise ProtocolError(f"{algorithm}: output layout {actual!r} does not match any recorded layout {expected!r}")


def _summary_text(report):
    s = report["summary"]
    return (f"{s['contract_count']} contracts, {s['case_count']} distinct active cases, "
            f"{s['observation_count']} active observations, {s['excluded_observation_count']} excluded observations. "
            f"{s['implemented_count']} implemented, {s['paired_count']} with shared Classic/SMAX inputs, "
            f"{s['heldout_count']} with held-out evidence.")


def _field_text(fields):
    return ", ".join(f"{key} ({' / '.join(types) if isinstance(types, list) else types})"
                     for key, types in fields.items()) or "∅"


def render(report, format="text"):
    """Export a queried registry as JSON, Markdown, or a plain-text summary and index."""
    if format == "json":
        return json.dumps(report, indent=2, sort_keys=True)
    contracts = report["contracts"]
    summary = _summary_text(report)
    if format == "text":
        return "\n".join([summary, *(f"{name}  {row['status']}  {row['observation_count']} active observations"
                                     for name, row in contracts.items())])
    if format != "markdown":
        raise ProtocolError(f"unknown registry format {format!r}")
    lines = ["# Trace contract registry", "", summary, "",
             "Counts and availability describe whole contracts. Held-out samples may come from any active edition.", "",
             "| Algorithm | Domain | Active cases | Active observations | Excluded observations | Editions | Shared inputs | Held-out | Candidate |",
             "| --- | --- | ---: | ---: | ---: | --- | ---: | --- | --- |"]
    for name, row in contracts.items():
        lines.append(f"| `{name}` | {row['domain']} | {row['case_count']} | {row['observation_count']} | "
                     f"{row['excluded_observation_count']} | {', '.join(row['editions']) or '—'} | "
                     f"{row['shared_inputs']} | {'yes' if row['heldout'] else 'no'} | {row['status']} |")
    for name, row in contracts.items():
        lines.extend(["", f"## `{name}`", "",
                      "**Catalogs** " + (", ".join(row["catalogs"]) or "uncataloged"),
                      "", "**Input fields** " + _field_text(row["input_fields"])])
        if row["output_variants"]:
            lines.append("")
        for variant in row["output_variants"]:
            lines.append(f"- **Output ({variant['observations']} observations)** {_field_text(variant['fields'])}")
        if row["heldout_suites"]:
            lines.extend(["", "**Suites containing held-out cases** " + ", ".join(row["heldout_suites"])])
        if row["excluded_output_variants"]:
            lines.extend(["", "**Excluded editions** " + ", ".join(row["excluded_editions"]),
                          "", "**Excluded input fields** " + _field_text(row["excluded_input_fields"]), ""])
            for variant in row["excluded_output_variants"]:
                lines.append(f"- **Excluded output ({variant['observations']} observations)** {_field_text(variant['fields'])}")
    return "\n".join(lines)
