"""Execute the Classic native capture and climate contracts on a fresh fixture."""

from pathlib import Path

from classic_smac import runtime
from combat.trace_runner import source_hash
from economy import blocks
from planet_events import climate_original as climate_contract, native_original as native_contract
import original
from classic_smac_events import climate_original, native_original
from planet_events.climate_original import validate_input
from planet_events.native_original import validate_case


MODULES = {module.ALGORITHM: module for module in (native_original, climate_original)}
FUNCTIONS = {algorithm: module.FUNCTIONS for algorithm, module in MODULES.items()}


def validate(algorithm, values):
    if algorithm == native_original.ALGORITHM:
        validate_case({"algorithm": algorithm, "input": values})
    else:
        validate_input(values)


def probe(oracle, algorithm, values):
    return MODULES[algorithm].observe(oracle, values)


if __name__ == "__main__":
    sources = [__file__, climate_original.__file__, native_original.__file__, runtime.__file__,
               blocks.__file__, original.__file__, climate_contract.__file__, native_contract.__file__]
    root = Path(__file__).resolve().parents[1]
    metadata = {"sources": {str(Path(path).resolve().relative_to(root)): source_hash(path) for path in sources}}
    raise SystemExit(runtime.run(probe, FUNCTIONS, validate, metadata=metadata))
