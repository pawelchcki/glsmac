"""Fingerprint-gated PE loading and bounded cdecl execution for Classic SMAC."""

import argparse
import hashlib
from pathlib import Path
import sys

from original import OriginalOracle, ProbeError
from protocol import ProtocolError, load_request, write_response


EXECUTABLE_SHA256 = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
EXECUTABLE_SIZE = 3_190_840
IMAGE_BASE = 0x00400000
IMAGE_SIZE = 0x0060F000


def load_image(path):
    executable = path.read_bytes()
    if len(executable) != EXECUTABLE_SIZE or hashlib.sha256(executable).hexdigest() != EXECUTABLE_SHA256:
        raise ProbeError("unsupported Classic terran.exe fingerprint")
    try:
        import pefile
    except ImportError as error:
        raise ProbeError("install the pinned reference dependencies") from error
    with pefile.PE(data=executable, fast_load=True) as pe:
        if (pe.FILE_HEADER.Machine, pe.OPTIONAL_HEADER.ImageBase,
            pe.OPTIONAL_HEADER.SizeOfImage) != (0x14C, IMAGE_BASE, IMAGE_SIZE):
            raise ProbeError("unexpected Classic PE architecture or layout")
        return pe.get_memory_mapped_image()


class ClassicOracle:
    def __init__(self, path):
        # The generic executor imports Unicorn only after load_image succeeds.
        self.exe_path = path
        self._engine = OriginalOracle(load_image(path))
        self.image = self._engine.image
        self.engine_version = self._engine.unicorn.__version__

    def execute(self, algorithm, arguments, fixture=(), *, function, **options):
        # Explicit Classic entry and dependencies. A private key bypasses all
        # of the SMAX helper-specific address and instruction-limit defaults.
        return self._engine.execute("classic." + algorithm, arguments, fixture,
                                    function=function, **options)


def run(probe, functions, validate, *, metadata=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            if case["algorithm"] not in functions:
                raise ProtocolError(f"unknown Classic algorithm: {case['algorithm']}")
            validate(case["algorithm"], case["input"])
        oracle = ClassicOracle(args.exe)
        results = []
        for case in cases:
            try:
                output = probe(oracle, case["algorithm"], case["input"])
            except (ProbeError, ProtocolError) as error:
                raise ProbeError(f"{case['id']}: {error}") from error
            results.append({"id": case["id"], "status": "ok", "output": output})
        used = sorted({case["algorithm"] for case in cases})
        write_response({
            **(metadata or {}),
            "name": "smac-gog-classic", "kind": "original-executable",
            "executable_sha256": EXECUTABLE_SHA256,
            "adapter_version": 1, "engine": "unicorn", "engine_version": oracle.engine_version,
            "functions": [
                {"algorithm": algorithm, "function": name, "address": hex(start), "end": hex(end)}
                for algorithm in used for name, start, end in functions[algorithm]
            ],
        }, results)
    except (OSError, ProbeError, ProtocolError) as error:
        print(f"Classic original adapter: {error}", file=sys.stderr)
        return 1
    return 0
