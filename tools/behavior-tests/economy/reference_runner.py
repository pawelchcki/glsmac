"""Common protocol and provenance for bounded original economy probes."""

import argparse
import hashlib
from pathlib import Path
import sys

import original
from protocol import ProtocolError, load_request, write_response


def run_contract(source, algorithm, validate, probe, functions, dependencies):
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path, required=True)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            if case["algorithm"] != algorithm:
                raise ProtocolError(f"unsupported algorithm: {case['algorithm']}")
            validate(case["input"])
        image = original.load_image(args.exe)
        oracle = original.OriginalOracle(image)
        results = [
            {"id": case["id"], "status": "ok", "output": probe(oracle, case["input"])}
            for case in cases
        ]
        paths = [Path(source), Path(__file__), Path(original.__file__), *dependencies]
        hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
        write_response({
            "name": f"smacx-original-{algorithm}", "kind": "original-executable",
            "executable_sha256": original.EXECUTABLE_SHA256, "adapter_version": 1,
            "contract": algorithm, "unicorn_version": oracle.unicorn.__version__,
            "source_sha256": hashes,
            "functions": [{"name": name, "start": hex(start), "end_exclusive": hex(end)}
                          for name, start, end in functions],
        }, results)
    except (OSError, ValueError, original.ProbeError) as error:
        print(f"Original economy adapter: {error}", file=sys.stderr)
        return 1
    return 0
