"""Call the Classic city vehicle price helper and observe its surcharge output."""
import struct

from classic_smac import combat as layout, core
from classic_smac.economy_energy import BASE, BASE_SIZE
from classic_smac_deep.ecology_garrison import FACILITIES
from original import PROTOTYPE_BASE_COST, ProbeError
from units_facilities.production_original import ALGORITHM, CHASSIS, OUTPUT_SLOT

FUNCTIONS = (
    ("veh_cost", 0x5D9810, 0x5D9974),
    ("base_cost", 0x5BD4B0, 0x5BD4EC),
    *core.FUNCTIONS[PROTOTYPE_BASE_COST],
    FACILITIES[1],
)


def observe(oracle, data):
    unit = data["unit_id"]
    owner = unit // 64
    triad = data.get("triad", 0)
    chassis = CHASSIS[triad]
    prototype = bytearray(layout.RECORD_SIZE)
    prototype[36:40] = bytes([chassis, 0, 0, data.get("reactor", 1)])
    prototype[41:43] = bytes([data["stored_rows"], data["plan"]])
    prototype[48] = 4 if data.get("prototyped") else 0
    installed = bytearray(16)
    if data.get("skunkworks"):
        installed[10 // 8] |= 1 << (10 % 8)
    fixture = [
        (layout.PROTOTYPES + unit * layout.RECORD_SIZE, bytes(prototype)),
        (BASE + data["base_id"] * BASE_SIZE + 140, bytes(installed)),
        (layout.CHASSIS_TRIAD + 144 * chassis, bytes((triad, 0, 0, 2, 0))),
        (layout.WEAPON_OFFENSE, bytes((data["offense"] & 255, 0, 0, data.get("component_cost", 1)))),
        (layout.ARMOR_DEFENSE + 2, bytes((2,))),
        (OUTPUT_SLOT, core.word(-1)),
    ]
    if owner:
        fixture.extend((
            (layout.FACTION_RULE_FLAGS + owner * layout.FACTION_RULE_STRIDE,
             core.word(0x200 if data["free_prototypes"] else 0)),
            (0x95D1B0 + owner * layout.FACTION_STRIDE, core.word(data["difficulty"])),
            (0x9BA480 + triad * 4, core.word(data["surcharge_percent"])),
        ))
    flag = (OUTPUT_SLOT, OUTPUT_SLOT + 4)
    rows, (raw_flag,) = oracle.execute(
        ALGORITHM, (unit, data["base_id"], OUTPUT_SLOT), fixture, function=FUNCTIONS[0],
        dependencies=[fn[1:] for fn in FUNCTIONS[1:]], mutable=(flag,),
        readback=(flag,), allow_argument_writes=True, timeout_microseconds=1_000_000,
    )
    present, = struct.unpack("<i", raw_flag)
    if present not in (0, 1):
        raise ProbeError("Classic veh_cost did not write the surcharge flag")
    return {"production_rows": rows, "has_prototype_surcharge": bool(present)}
