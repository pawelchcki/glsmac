"""Run a bounded combat contract against the fingerprinted local executable."""

import argparse
import hashlib
from pathlib import Path
import sys

import original
from protocol import ProtocolError, load_request, write_response


def source_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_adapter(source, algorithm, functions, validate_case, observe):
    parser = argparse.ArgumentParser(description=f"Record original {algorithm} observations")
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        inputs = [validate_case(case) for case in cases]
        oracle = original.OriginalOracle(original.load_image(args.exe))
        metadata = oracle.metadata()
        del metadata["function"], metadata["address"]
        metadata.update(
            contract=algorithm,
            adapter_sha256=source_hash(source),
            oracle_sha256=source_hash(original.__file__),
            runner_sha256=source_hash(__file__),
            functions=[{"name": name, "entry": f"0x{start:08X}", "end": f"0x{end:08X}"}
                       for name, start, end in functions],
        )
        results = []
        for case, values in zip(cases, inputs, strict=True):
            try:
                output = observe(oracle, values)
            except original.ProbeError as error:
                raise original.ProbeError(f"{case['id']}: {error}") from error
            results.append({"id": case["id"], "status": "ok", "output": output})
        write_response(metadata, results)
    except (OSError, UnicodeError, ProtocolError, original.ProbeError) as error:
        print(f"{algorithm}: {error}", file=sys.stderr)
        return 1
    return 0
