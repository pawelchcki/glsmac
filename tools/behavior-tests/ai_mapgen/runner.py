"""Common CLI for bounded, read-only original calls with per-module fixture builders."""

import argparse
import hashlib
from pathlib import Path
import platform
import sys

import original
from protocol import ProtocolError, load_request, write_response


def fields(value, names):
    if not isinstance(value, dict) or set(value) != set(names):
        raise ProtocolError(f"expected fields {sorted(names)}")


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ProtocolError(f"{name} must be an integer in {low}..{high}")


def boolean(value, name):
    if type(value) is not bool:
        raise ProtocolError(f"{name} must be boolean")


def run(module_path, functions, validate, probe):
    parser = argparse.ArgumentParser(description="Execute synthetic original-game fixtures")
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            validate(case)
        oracle = original.OriginalOracle(original.load_image(args.exe))
        import pefile
        metadata = oracle.metadata()
        del metadata["function"], metadata["address"]
        metadata.update(
            python_version=platform.python_version(), pefile_version=pefile.__version__,
            functions=[{"name": name, "address": f"0x{start:08X}", "end": f"0x{end:08X}"}
                       for name, start, end in functions],
            source_sha256={Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest()
                           for p in (original.__file__, __file__, module_path)},
        )
        results = []
        for case in cases:
            try:
                output = probe(oracle, case["algorithm"], case["input"])
            except original.ProbeError as exc:
                raise original.ProbeError(f"{case['id']}: {exc}") from exc
            results.append({"id": case["id"], "status": "ok", "output": output})
        write_response(metadata, results)
    except (ProtocolError, original.ProbeError, OSError) as exc:
        sys.exit(f"original adapter: {exc}")
