"""Observe project effects on a base's energy accounts and facility redundancy."""

from pathlib import Path
import struct

from economy import blocks, economy_energy_original as energy
from economy.reference_runner import run_contract
from original import ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "smax.project_energy_and_redundancy.v1"
PROJECT_TABLE = 0x009A6514
FIRST_PROJECT = 70
PROJECTS = {"supercollider": 82, "theory_of_everything": 88, "space_elevator": 97,
            "cloudbase_academy": 105, "planetary_energy_grid": 106}
PROJECT_SITES = {"destroyed": -2, "unbuilt": -1, "local": 0, "same_owner": 1, "foreign": 2}
REDUNDANT = ("redundant", 0x005BA030, 0x005BA0DD)
BASE_STRIDE = 308
BASE_COUNT = 0x009A64CC
BEFORE_STOCKPILE = 0x004EC32F
FACILITIES = {"energy_bank", "network_node", "biology_lab", "fusion_lab", "research_hospital"}
STOCKPILE = -69
FUNCTIONS = tuple((name, *bounds) for name, bounds in zip(
    ("base_energy through stockpile accounting", "black_market", "facility bit", "abs"),
    energy.CODE, strict=True)) + (REDUNDANT,)


def validate_input(data):
    _fields(data, {"owner", "intake", "psych", "labs", "facilities", "projects",
                   "mineral_surplus", "current_stockpile", "previous_stockpile"})
    for name, low, high in (("owner", 1, 7), ("intake", 0, 12000), ("psych", 0, 10),
                            ("labs", 0, 10), ("mineral_surplus", -32, 255)):
        _integer(data[name], low, high, name)
    if data["psych"] + data["labs"] > 10:
        raise ProtocolError("psych and labs exceed ten slider ticks")
    _fields(data["projects"], PROJECTS)
    for project, site in data["projects"].items():
        if type(site) is not str or site not in PROJECT_SITES:
            raise ProtocolError(f"unknown site for {project}")
    facilities = data["facilities"]
    if (not isinstance(facilities, list) or any(type(name) is not str or name not in FACILITIES
                                                 for name in facilities)
            or len(set(facilities)) != len(facilities)):
        raise ProtocolError("expected distinct supported facility names")
    for field in ("current_stockpile", "previous_stockpile"):
        if type(data[field]) is not bool:
            raise ProtocolError(f"{field} must be boolean")


def fixture(data):
    owner = data["owner"]
    fields, mutable = energy.fixture({
        "width": 32, "flat": True, "base_xy": [4, 4], "hq_xy": [4, 4], "faction_id": owner,
        "efficiency": 0, "intake": data["intake"], "convoy_in": 0, "convoy_out": 0,
        "psych_tenths": data["psych"], "labs_tenths": data["labs"], "facilities": data["facilities"],
    })
    fields = dict(fields)
    sites = bytearray(fields[PROJECT_TABLE])
    for name, site in data["projects"].items():
        struct.pack_into("<i", sites, 4 * (PROJECTS[name] - FIRST_PROJECT), PROJECT_SITES[site])
    fields[PROJECT_TABLE] = sites

    # Keep the existing current-base and HQ fixture. Add a second base of the
    # same owner and a foreign base so city and faction effects are separable.
    bases = fields[energy.BASE]
    for index, base_owner in ((1, owner), (2, owner % 7 + 1)):
        bases.extend(bytes(BASE_STRIDE))
        struct.pack_into("<hhBBB", bases, index * BASE_STRIDE, 4 + 2 * index, 4,
                         base_owner, base_owner, 1)
    fields[BASE_COUNT] = energy.word(3)
    for offset, field in ((68, "previous_stockpile"), (80, "current_stockpile")):
        struct.pack_into("<i", bases, offset, STOCKPILE if data[field] else 0)
    struct.pack_into("<i", bases, 0xD4, data["mineral_surplus"])
    return fields, mutable


def observe(oracle, data):
    fields, mutable = fixture(data)
    cpu = blocks.Blocks(oracle.image, energy.CODE, fields.items(), mutable)
    result = {}
    start = energy.ENTRY
    for name, end in (("allocation", energy.AFTER_SPLIT), ("after_projects", energy.AFTER_FACILITIES),
                      ("before_stockpile", BEFORE_STOCKPILE), ("before_mood", energy.BEFORE_MOOD)):
        cpu.run(start, end, {"esp": energy.STACK + 508} if start == energy.ENTRY else None)
        result[name] = {key: cpu.i32(energy.BASE + offset) for key, offset in energy.TOTALS.items()}
        start = end

    # Only the project site table and site-owner bytes are visible to this call.
    ownership = [(PROJECT_TABLE, bytes(fields[PROJECT_TABLE]))]
    for base_id in range(3):
        offset = base_id * BASE_STRIDE + 4
        ownership.append((energy.BASE + offset, bytes([fields[energy.BASE][offset]])))
    result["redundant"] = {}
    for name, facility in (("energy_bank", 7), ("aerospace_complex", 29)):
        value = oracle.execute(ALGORITHM, (facility, data["owner"]), ownership, function=REDUNDANT)
        if value not in (0, 1):
            raise ProbeError("unexpected project redundancy predicate value")
        result["redundant"][name] = bool(value)
    return result


if __name__ == "__main__":
    raise SystemExit(run_contract(__file__, ALGORITHM, validate_input, observe, FUNCTIONS,
                                  [Path(blocks.__file__), Path(energy.__file__)]))
