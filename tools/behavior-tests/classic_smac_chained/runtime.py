"""Run a whole chain in one fingerprint-gated Classic world, restored between cases."""

import argparse
from importlib.metadata import version
from pathlib import Path
import sys

from base_lifecycle import runtime as segment_runtime
from combat.trace_runner import source_hash
from protocol import ProtocolError, load_request, write_response
import unicorn_runtime
from unicorn_runtime import ProbeError


def run(source, algorithm, validate_case, observe, initialize=None, *, extra_sources=()):
    parser = argparse.ArgumentParser(description=algorithm)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            validate_case(case)
        world = segment_runtime.BaseRuntime(args.exe, edition="classic")
        if initialize:
            initialize(world)
        world.snapshot()
        results = []
        for case in cases:
            world.restore()
            try:
                output = observe(world, case["input"])
            except (ProtocolError, ProbeError) as error:
                raise ProbeError(f"{case['id']}: {error}") from error
            results.append({"id": case["id"], "status": "ok", "output": output})
        metadata = {
            "kind": "original-executable", "name": "smac-gog-classic",
            "contract": algorithm, "executable_sha256": world.executable_sha256,
            "adapter_version": 1, "engine": "unicorn", "engine_version": version("unicorn"),
            "pefile_version": version("pefile"), "adapter_sha256": source_hash(source),
            "runner_sha256": source_hash(__file__),
            "segment_runtime_sha256": source_hash(segment_runtime.__file__),
            "runtime_sha256": source_hash(unicorn_runtime.__file__),
        }
        if extra_sources:
            root = Path(__file__).resolve().parents[1]
            metadata["source_sha256"] = {
                str(Path(path).resolve().relative_to(root)): source_hash(path) for path in extra_sources
            }
        write_response(metadata, results)
    except (OSError, ProtocolError, ProbeError) as error:
        print(f"{algorithm}: {error}", file=sys.stderr)
        return 1
    return 0
