"""Record Classic Council agenda, ballots and purchase terms on the pinned original."""
import argparse
from importlib.metadata import version
from pathlib import Path
import sys

from base_lifecycle import runtime
from classic_smac_events import diplomacy_council as council
from combat.trace_runner import source_hash
from diplomacy_deep.council_original import ALGORITHM, validate_case
from protocol import ProtocolError, load_request, write_response
import unicorn_runtime
from unicorn_runtime import ProbeError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        validate_case(case)
    rt = runtime.BaseRuntime(args.exe, edition="classic")
    council.initialize(rt)
    rt.snapshot()
    results = []
    for case in cases:
        rt.restore()
        try:
            output = council.observe(rt, case["input"])
        except ProbeError as error:
            raise ProbeError(f"{case['id']}: {error}") from error
        results.append({"id": case["id"], "status": "ok", "output": output})
    write_response({
        "kind": "original-executable", "name": "smac-gog-classic", "contract": ALGORITHM,
        "executable_sha256": rt.executable_sha256, "adapter_version": 1,
        "engine": "unicorn", "engine_version": version("unicorn"), "pefile_version": version("pefile"),
        "adapter_sha256": source_hash(council.__file__), "runner_sha256": source_hash(__file__),
        "segment_runtime_sha256": source_hash(runtime.__file__),
        "runtime_sha256": source_hash(unicorn_runtime.__file__),
        "entries": {"agenda": hex(council.AGENDA_LOOP), "preference": hex(council.WANTS_PROP),
                    "ballot": hex(council.GET_VOTE), "purchase": hex(council.BUY_VOTE_AFTER_SETUP)}
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProbeError, ProtocolError) as error:
        sys.exit(f"Classic Council: {error}")
