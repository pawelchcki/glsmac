"""Fingerprint-gated Classic unit repair, monolith and mobility reference runner."""
from hashlib import sha256
from pathlib import Path

from classic_smac import combat as layout, core, runtime
from classic_smac_deep import interception
from economy import blocks
import original
from protocol import ProtocolError
from units_facilities import checkpoints, mobility_original, repair_original

from . import unit_mobility, unit_repair


FUNCTIONS = {unit_mobility.ALGORITHM: unit_mobility.FUNCTIONS,
             unit_repair.ALGORITHM: unit_repair.FUNCTIONS}


def expansion_only(values):
    if values.get("unit") in ("ogre1", "ogre2", "ogre3"):
        return "Battle Ogre"
    if values.get("facility") == "brood_pit":
        return "Brood Pit"
    if values.get("project") == "cloudbase_academy" or values.get("cloudbase_owner") is not None:
        return "Cloudbase Academy"
    if "fuel_nanocells" in values.get("abilities", []):
        return "Fuel Nanocells"
    return None


def validate(algorithm, values):
    validators = {unit_mobility.ALGORITHM: mobility_original.validate_case,
                  unit_repair.ALGORITHM: repair_original.validate_case}
    if algorithm not in validators:
        raise ProtocolError("unknown Classic unit contract")
    validators[algorithm]({"algorithm": algorithm, "input": values})
    excluded = expansion_only(values)
    if excluded:
        raise ProtocolError(f"{excluded} requires the expansion")


def observe(oracle, algorithm, values):
    if algorithm == unit_repair.ALGORITHM:
        return unit_repair.observe(oracle, values)
    return unit_mobility.observe(oracle, values)


def source_hashes():
    root = Path(__file__).resolve().parents[1]
    sources = [Path(__file__), *(Path(module.__file__) for module in (
        unit_mobility, unit_repair, layout, core, runtime, original, interception, blocks,
        mobility_original, repair_original, checkpoints))]
    return {str(path.resolve().relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in sources}


if __name__ == "__main__":
    raise SystemExit(runtime.run(observe, FUNCTIONS, validate, metadata={"adapter_sha256": source_hashes()}))
