"""Path and evidence bindings shared by the asset-free trace reports."""

from dataclasses import dataclass
import os
from pathlib import Path
import re

import audit as reference_audit
from compare import read_json, validate_observations
from fast import load_catalog as load_regression_catalog
from protocol import ProtocolError, probe_request
from unicorn_runtime import EXECUTABLE_EDITIONS


@dataclass(frozen=True)
class CatalogEntry:
    catalog: Path
    suite: str
    cases: Path
    observations: Path


def documents(root):
    """Walk public JSON inputs in stable order, skipping private build/runtime trees."""
    for directory, subdirs, names in os.walk(root):
        subdirs[:] = sorted(d for d in subdirs if not d.startswith(".")
                            and d not in {"__pycache__", "build", "node_modules"})
        for name in sorted(names):
            if name.endswith(".json") and not name.startswith("."):
                yield (Path(directory) / name).relative_to(root)


def entries_for_catalog(root, path):
    value = read_json(root / path)
    if not isinstance(value, dict):
        raise ProtocolError(f"{path}: expected a catalog object")
    directory = value.get("directory", ".")
    if not isinstance(directory, str) or (directory != "." and not re.fullmatch(r"[a-z0-9_-]+", directory)):
        raise ProtocolError(f"{path}: invalid catalog directory")
    # audit.py replays <collection>/reference-catalog.json from behavior-tests.
    # UI and economy run their own catalog.json from the catalog's directory.
    base = (Path() if path.name == "reference-catalog.json" else path.parent) / directory
    if "suites" in value:
        load_regression_catalog(root / path)
    rows = reference_audit.load_references(root / path, allow_empty=(path == Path("ui/pending-catalog.json")))
    return [CatalogEntry(path, row["id"], base / row["cases"], base / row["observations"]) for row in rows]


def catalog_entries(root, catalogs=None):
    """Return canonical root-relative paths for all entries of the selected catalogs."""
    root = Path(root).resolve()
    if not root.is_dir():
        raise ProtocolError(f"missing behavior-tests directory: {root}")
    if catalogs is None:
        paths = [path for path in documents(root) if path.name.endswith("catalog.json")]
        if not paths:
            raise ProtocolError(f"no reference catalogs found under {root}")
    else:
        paths = ((root / path).resolve().relative_to(root) for path in catalogs)
    return [entry for path in sorted(set(paths)) for entry in entries_for_catalog(root, path)]


def executable_pins(additional_pins):
    pins = dict(EXECUTABLE_EDITIONS)
    for digest in additional_pins:
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ProtocolError(f"invalid executable pin {digest!r}")
        pins.setdefault(digest, "other")
    return pins


def check_reference_outputs(rows):
    for case_id, output in rows:
        status = output.get("status")
        if status in ("unsupported", "error", "errors"):
            raise ProtocolError(f"{case_id}: failed reference status {status!r}")


def reference_edition(reference, path, cases, pins=EXECUTABLE_EDITIONS):
    """Check independent edition identifiers against the pinned executable SHA-256."""
    digest = reference["executable_sha256"]
    if digest not in pins:
        raise ProtocolError(f"unrecognized executable SHA-256 {digest}")
    edition = pins[digest]
    # Reference adapters name their edition independently of the hash. Some
    # contracts additionally declare an executable as a fixture input.
    for value, label in ((reference["name"], "adapter name"), (path.name, "filename")):
        for prefix, expected in (("smacx-", "alien-crossfire"), ("smac-classic-", "classic"),
                                 ("smac-gog-classic-", "classic")):
            if value.startswith(prefix) and edition != expected:
                raise ProtocolError(f"{label} {value!r} conflicts with executable SHA-256")

    def check_identity(source, label):
        if not isinstance(source, dict):
            return
        if "executable" in source:
            expected = {"terran.exe": "classic", "terranx.exe": "alien-crossfire"}
            name = source["executable"]
            if not isinstance(name, str) or not name or expected.get(name, "other") != edition:
                raise ProtocolError(f"{label} executable conflicts with recorded SHA-256")
        if "edition" in source and source["edition"] != edition:
            raise ProtocolError(f"{label} edition conflicts with recorded SHA-256")

    check_identity(reference, "reference")
    for case in cases:
        check_identity(case["input"], case["id"])
        check_identity(case["input"].get("fixture"), case["id"])
    return edition


def archived_catalogs(root, catalogs=None):
    """Read static-integrity-only catalog declarations, including on filtered runs."""
    lanes = root / "lanes.json"
    if not lanes.exists():
        return set()
    value = read_json(lanes)
    if not isinstance(value, dict) or not isinstance(value.get("archived"), list):
        raise ProtocolError("lanes.json: expected archived catalog array")
    result = set()
    for entry in value["archived"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("catalog"), str):
            raise ProtocolError("lanes.json: invalid archived catalog")
        path = Path(entry["catalog"])
        exists = path in catalogs if catalogs is not None else (root / path).is_file()
        if path.is_absolute() or ".." in path.parts or not exists or path in result:
            raise ProtocolError(f"lanes.json: missing or duplicate archived catalog {path}")
        result.add(path)
    return result


def validated_pair(root, entry, *, additional_pins=()):
    try:
        suite = read_json(root / entry.cases)
        evidence = read_json(root / entry.observations)
        outputs = validate_observations(evidence, suite)
        check_reference_outputs(outputs.items())
        request = probe_request(suite)
        reference_edition(evidence["reference"], entry.observations, request["cases"], executable_pins(additional_pins))
        return request, evidence
    except (OSError, ValueError) as error:
        raise ProtocolError(f"{entry.catalog} / {entry.suite}: {error}") from error


def domain_for(algorithm):
    """Use the contract's wire namespace for domain totals and selection."""
    family, dot, _ = algorithm.partition(".")
    return family if dot else "unqualified"
