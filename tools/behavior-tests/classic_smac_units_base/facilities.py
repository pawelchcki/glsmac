"""Record Classic population, facility upkeep and design price contracts."""
from hashlib import sha256
from pathlib import Path

from classic_smac.runtime import run
from classic_smac_units_base import facilities_growth as growth
from classic_smac_units_base import facilities_production as production
from classic_smac_units_base import facilities_upkeep as upkeep
from protocol import ProtocolError
from units_facilities import growth_original, production_original, upkeep_original

HANDLERS = {module.ALGORITHM: module for module in (growth, production, upkeep)}
FUNCTIONS = {key: module.FUNCTIONS for key, module in HANDLERS.items()}
VALIDATORS = {module.ALGORITHM: module.validate_case
              for module in (growth_original, production_original, upkeep_original)}


def exclusion(algorithm, data):
    if algorithm == production.ALGORITHM and data["brood_pit"]:
        return "Brood Pit"
    if algorithm != upkeep.ALGORITHM:
        return None
    if data.get("query") == "availability":
        if max(data["facility"], *data["queue"], *data["installed"], 0) > 33:
            return "expansion facility ID"
        if data["project"] != "none" and data["project"] not in upkeep.SHARED_PROJECTS:
            return "expansion project"
        if data["alien"]:
            return "alien faction"
    else:
        if data["current_item"] < -33 or any(row["id"] > 33 for row in data["facilities"]):
            return "expansion facility ID"
        if any(row["kind"] != "starting_facility" or row["facility"] > 33 for row in data["bonuses"]):
            return "expansion faction bonus"
    return None


def validate(algorithm, data):
    if algorithm not in VALIDATORS:
        raise ProtocolError("unknown Classic facility contract")
    VALIDATORS[algorithm]({"algorithm": algorithm, "input": data})
    reason = exclusion(algorithm, data)
    if reason:
        raise ProtocolError(f"unavailable in Classic: {reason}")


def probe(oracle, algorithm, data):
    return HANDLERS[algorithm].observe(oracle, data)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    sources = [Path(__file__).resolve(), *(Path(module.__file__).resolve() for module in HANDLERS.values())]
    sources.extend(root / path for path in ("classic_smac/runtime.py", "original.py", "economy/blocks.py",
                                            "units_facilities/checkpoints.py"))
    provenance = {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in sources}
    raise SystemExit(run(probe, FUNCTIONS, validate, metadata={"adapter_sha256": provenance}))
