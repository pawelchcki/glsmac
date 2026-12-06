"""Observe the original vehicle production row quote and prototype output flag."""

import struct

from combat.trace_runner import run_adapter
from combat_original import FACTION_RULE_FLAGS, FACTION_RULE_STRIDE, PROTOTYPES, RECORD_SIZE
from original import FACTION_STRIDE, OriginalOracle, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "unit.base_production_quote.v1"
FUNCTIONS = (
    ("veh_cost", 0x005C1850, 0x005C1A1D),
    ("base_cost", 0x005A5D00, 0x005A5D3F),
    ("proto_cost", 0x005A5A60, 0x005A5CE1),
    ("facility bitfield", 0x0050BA00, 0x0050BA27),
)
OUTPUT_SLOT = 0x009F0000
BASE = 0x0097D040
CHASSIS = (0, 3, 5)  # synthetic infantry, foil and needlejet records


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown unit production contract")
    v = case["input"]
    _fields(v, {"unit_id", "stored_rows", "base_id", "plan", "offense", "brood_pit"},
            {"prototyped", "free_prototypes", "difficulty", "triad", "reactor",
             "skunkworks", "surcharge_percent", "component_cost"})
    _integer(v["unit_id"], 0, 511, "unit_id")
    _integer(v["stored_rows"], 0, 255, "stored_rows")
    _integer(v["base_id"], 0, 7, "base_id")
    _integer(v["plan"], 0, 14, "plan")
    _integer(v["offense"], -1, 16, "offense")
    if type(v["brood_pit"]) is not bool:
        raise ProtocolError("brood_pit must be boolean")
    common = {"unit_id", "stored_rows", "base_id", "plan", "offense", "brood_pit"}
    if v["unit_id"] >= 64:
        _fields(v, common | {"prototyped", "free_prototypes", "difficulty", "triad", "reactor",
                             "skunkworks", "surcharge_percent", "component_cost"})
        for key in ("prototyped", "free_prototypes", "skunkworks"):
            if type(v[key]) is not bool:
                raise ProtocolError(f"{key} must be boolean")
        for key, low, high in (("difficulty", 0, 5), ("triad", 0, 2), ("reactor", 1, 4),
                               ("component_cost", 1, 32), ("surcharge_percent", 0, 200)):
            _integer(v[key], low, high, key)
    else:
        _fields(v, common)
    return v


def observe(oracle, v):
    unit = v["unit_id"]
    owner = unit // 64
    triad = v.get("triad", 0)
    chassis = CHASSIS[triad]
    reactor = v.get("reactor", 1)
    prototype = bytearray(RECORD_SIZE)
    prototype[36:40] = bytes([chassis, 0, 0, reactor])
    prototype[41:43] = bytes([v["stored_rows"], v["plan"]])
    prototype[48] = 4 if v.get("prototyped") else 0
    installed = bytearray(16)
    if v["brood_pit"]:
        installed[35 // 8] |= 1 << (35 % 8)
    if v.get("skunkworks"):
        installed[10 // 8] |= 1 << (10 % 8)
    fixture = [
        (PROTOTYPES + unit * RECORD_SIZE, bytes(prototype)),
        (BASE + v["base_id"] * 308 + 140, bytes(installed)),
        (OUTPUT_SLOT, struct.pack("<i", -1)),
    ]
    components = {"chassis_id": chassis, "triad": triad, "chassis_cost": 2, "missile": False,
                  "weapon_id": 0, "offense": v["offense"], "weapon_mode": 0,
                  "weapon_cost": v.get("component_cost", 1), "armor_id": 0, "armor_cost": 2}
    fixture.extend(OriginalOracle.prototype_fixture(components))
    if owner:
        fixture.extend((
            (FACTION_RULE_FLAGS + owner * FACTION_RULE_STRIDE,
             struct.pack("<I", 0x200 if v["free_prototypes"] else 0)),
            (0x0096C9E8 + owner * FACTION_STRIDE, struct.pack("<i", v["difficulty"])),
            (0x00949790 + triad * 4, struct.pack("<i", v["surcharge_percent"])),
        ))
    flag = (OUTPUT_SLOT, OUTPUT_SLOT + 4)
    rows, (raw_flag,) = oracle.execute(
        ALGORITHM, (unit, v["base_id"], OUTPUT_SLOT), fixture, function=FUNCTIONS[0],
        dependencies=[(start, end) for _, start, end in FUNCTIONS[1:]], mutable=(flag,),
        readback=(flag,), allow_argument_writes=True, timeout_microseconds=1_000_000,
    )
    present = struct.unpack("<i", raw_flag)[0]
    if present not in (0, 1):
        raise ProbeError("veh_cost did not write its prototype surcharge flag")
    return {"production_rows": rows, "has_prototype_surcharge": bool(present)}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
