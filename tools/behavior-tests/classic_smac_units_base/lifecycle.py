"""Measure Classic base commerce, capture, growth, happiness and production."""

import argparse
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import sys

from base_lifecycle import capture_original, commerce_original, growth_original
from base_lifecycle import runtime as base_runtime
import unicorn_runtime
from base_lifecycle.runtime import BaseRuntime
from protocol import ProtocolError, load_request, write_response
from unicorn_runtime import ProbeError

from . import lifecycle_capture, lifecycle_commerce, lifecycle_growth


CONTRACTS = {
    capture_original.ALGORITHM: (capture_original.validate_case, lifecycle_capture),
    commerce_original.ALGORITHM: (commerce_original.validate_case, lifecycle_commerce),
    growth_original.ALGORITHM: (growth_original.validate_case, lifecycle_growth),
}


def supported(algorithm, data):
    if algorithm == commerce_original.ALGORITHM:
        return (all(not faction["alien"] for faction in data["factions"])
                and data["planetary_energy_grid_base"] == -1)
    if algorithm == capture_original.ALGORITHM:
        return not data["faction_techsteal"] and all(n <= 33 for n in data["facilities"])
    return data.get("energy_grid", "unbuilt") == "unbuilt"


def validate_case(case):
    algorithm = case["algorithm"]
    if algorithm not in CONTRACTS:
        raise ProtocolError("unknown Classic base lifecycle contract")
    CONTRACTS[algorithm][0](case)
    if not supported(algorithm, case["input"]):
        raise ProtocolError("fixture requires an expansion-only faction, facility or project")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            validate_case(case)
        runtimes = {}
        results = []
        for case in cases:
            algorithm = case["algorithm"]
            module = CONTRACTS[algorithm][1]
            if algorithm not in runtimes:
                rt = BaseRuntime(args.exe, edition="classic")
                if hasattr(module, "initialize"):
                    module.initialize(rt)
                rt.snapshot()
                runtimes[algorithm] = rt
            rt = runtimes[algorithm]
            rt.restore()
            try:
                output = module.observe(rt, case["input"])
            except ProbeError as error:
                raise ProbeError(f"{case['id']}: {error}") from error
            results.append(dict(id=case["id"], status="ok", output=output))
        identifiers = sorted(runtimes)
        paths = [Path(__file__), Path(base_runtime.__file__), Path(unicorn_runtime.__file__),
                 Path(capture_original.__file__)]
        paths.extend(Path(CONTRACTS[a][1].__file__) for a in identifiers)
        write_response(dict(
            kind="original-executable", name="smac-gog-classic", executable_sha256=rt.executable_sha256,
            adapter_version=1, engine="unicorn", engine_version=version("unicorn"),
            pefile_version=version("pefile"), algorithms=identifiers,
            adapter_sha256={path.name: sha256(path.read_bytes()).hexdigest() for path in paths},
        ), results)
    except (OSError, ProbeError, ProtocolError) as error:
        print(f"Classic base lifecycle: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
