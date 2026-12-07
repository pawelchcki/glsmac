"""CLI shared by the standalone, pinned GOG SMAX world-rule reference probes."""

import argparse
import hashlib
from pathlib import Path
import sys

import original
from protocol import ProtocolError, load_request, write_response


def run(adapter_file, functions, validate_case, observe):
    parser = argparse.ArgumentParser(description="Observe a bounded original world-rule fixture")
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            if case["algorithm"] not in functions:
                raise ProtocolError(f"unsupported algorithm: {case['algorithm']}")
            validate_case(case)
        oracle = original.OriginalOracle(original.load_image(args.exe))
        metadata = oracle.metadata()
        del metadata["function"], metadata["address"]
        metadata["functions"] = []
        for algorithm in sorted({case["algorithm"] for case in cases}):
            entries = functions[algorithm]
            if isinstance(entries, tuple) and isinstance(entries[0], str):
                entries = [entries]
            for name, start, end in entries:
                metadata["functions"].append({"algorithm": algorithm, "name": name,
                                              "entry": f"0x{start:08X}", "end": f"0x{end:08X}"})
        for label, path in (("adapter", adapter_file), ("runner", __file__), ("oracle", original.__file__)):
            metadata[f"{label}_sha256"] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        results = []
        for case in cases:
            try:
                output = observe(oracle, case)
            except original.ProbeError as error:
                raise original.ProbeError(f"{case['id']}: {error}") from error
            results.append({"id": case["id"], "status": "ok", "output": output})
        write_response(metadata, results)
    except (original.ProbeError, ProtocolError, OSError, UnicodeError) as error:
        print(f"world trace adapter: {error}", file=sys.stderr)
        return 1
    return 0
