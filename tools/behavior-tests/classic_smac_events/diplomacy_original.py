"""Record Classic treaty, trade, probe and acquisition fixtures in isolated PE runtimes."""

import argparse
import hashlib
from importlib.metadata import version
from pathlib import Path
import sys

from base_lifecycle.runtime import BaseRuntime
from diplomacy_deep import acquisition_original, probe_original, trade_original, treaty_original
from protocol import ProtocolError, load_request, write_response
from unicorn_runtime import ProbeError

from . import diplomacy_acquisition, diplomacy_probe, diplomacy_trade, diplomacy_treaty


TOPICS = {
    original.ALGORITHM: (original.validate_case, classic)
    for original, classic in (
        (treaty_original, diplomacy_treaty), (trade_original, diplomacy_trade),
        (probe_original, diplomacy_probe), (acquisition_original, diplomacy_acquisition),
    )
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    try:
        cases = load_request()["cases"]
        for case in cases:
            if case["algorithm"] not in TOPICS:
                raise ProtocolError(f"unknown Classic diplomacy contract {case['algorithm']}")
            validate, _ = TOPICS[case["algorithm"]]
            validate(case)

        runtimes = {}
        results = []
        for case in cases:
            _, module = TOPICS[case["algorithm"]]
            if module not in runtimes:
                rt = BaseRuntime(args.exe, edition="classic")
                if hasattr(module, "initialize"):
                    module.initialize(rt)
                rt.snapshot()
                runtimes[module] = rt
            rt = runtimes[module]
            rt.restore()
            try:
                output = module.observe(rt, case["input"])
            except (ProbeError, ValueError) as error:
                raise ProbeError(f"{case['id']}: {error}") from error
            results.append({"id": case["id"], "status": "ok", "output": output})
        files = [Path(__file__), *(Path(module.__file__) for module in runtimes)]
        write_response({
            "name": "smac-gog-classic", "kind": "original-executable",
            "executable_sha256": rt.executable_sha256, "adapter_version": 1,
            "engine": "unicorn", "engine_version": version("unicorn"),
            "pefile_version": version("pefile"),
            "adapter_files": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
        }, results)
    except (OSError, ProbeError, ProtocolError) as error:
        print(f"Classic diplomacy adapter: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
