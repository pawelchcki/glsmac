"""Original defense_value for a synthetic defender tile and optional attacker."""

import struct

from combat.trace_runner import run_adapter
from combat_original import (
    MAP_FIXTURE, MAP_HALF_WIDTH, MAP_POINTER, PROTOTYPES, RECORD_SIZE, VEHICLES,
    WEAPON_OFFENSE,
)
from original import ProbeError
from protocol import ProtocolError, _fields


ALGORITHM = "combat.terrain_defense.v1"
FUNCTIONS = (("defense_value", 0x005010C0, 0x0050134F),)
PROJECT_SITE = 0x009A6554  # Pholus Mutagen
BASE_OWNER = 0x0097D044
CHASSIS_TRIAD = 0x0094A379
TERRAIN_LABEL = 0x0090F550
LABEL_TABLE_POINTER = 0x009B90F8
LABEL_TABLE = 0x009F4000
INITIAL_LABEL = LABEL_TABLE + 0x2000
LABELS = {"rocky": 91, "forest": 291, "fungus": 338}
TRIADS = {"land": (0, 0), "sea": (3, 1), "air": (5, 2)}  # chassis, triad
# Prototype ID, chassis triad, weapon record, signed weapon offense.
PROFILES = {
    "infantry": (66, "land", 0, 1),
    "foil": (67, "sea", 0, 1),
    "aircraft": (68, "air", 0, 1),
    "mind_worms": (8, "land", 1, -1),
    "custom_psi": (69, "land", 1, -1),
}
SURFACES = {"clear": 0, "fungus": 0x20, "forest": 0x200000}
FEATURES = {"none": 0, "base": 1, "river": 0x80, "bunker": 0x800, "sensor": 0x80000000}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported terrain defense algorithm")
    values = case["input"]
    _fields(values, {"altitude", "rockiness", "surface", "feature", "attacker", "defender",
                     "pholus_owner"})
    for key, valid in (("altitude", range(8)), ("rockiness", range(3)),
                       ("pholus_owner", (-1, 1, 2, 7))):
        if type(values[key]) is not int or values[key] not in valid:
            raise ProtocolError(f"invalid {key}")
    options = {
        "surface": SURFACES,
        "feature": FEATURES,
        "defender": ("infantry", "foil", "custom_psi", "mind_worms"),
        "attacker": (*PROFILES, "none", "wild_worms"),
    }
    for key, choices in options.items():
        if not isinstance(values[key], str) or values[key] not in choices:
            raise ProtocolError(f"unsupported {key}")
    if values["altitude"] < 3:
        if (values["defender"] != "foil" or values["rockiness"] != 0
                or values["feature"] not in ("none", "base")
                or values["surface"] == "forest"
                or values["surface"] == "fungus" and values["altitude"] < 2):
            raise ProtocolError("unsupported ocean terrain fixture")
    elif values["defender"] == "foil":
        raise ProtocolError("land fixture requires a land defender")
    return values


def observe(oracle, values):
    # The target is (1, 1) on a four-column staggered map, away from record zero.
    tiles = bytearray(8 * 44)
    target = 2 * 44
    tiles[target] = values["altitude"] << 5
    tiles[target + 2] = 2  # defender's tile occupancy owner
    tiles[target + 5] = values["rockiness"] << 6
    items = 2 | SURFACES[values["surface"]] | FEATURES[values["feature"]]
    struct.pack_into("<I", tiles, target + 8, items)
    project_owner = values["pholus_owner"]
    controls = [
        (MAP_HALF_WIDTH, struct.pack("<i", 2)), (MAP_POINTER, struct.pack("<I", MAP_FIXTURE)),
        (MAP_FIXTURE, bytes(tiles)), (PROJECT_SITE, struct.pack("<i", 0 if project_owner >= 0 else -1)),
        (LABEL_TABLE_POINTER, struct.pack("<I", LABEL_TABLE)),
        (TERRAIN_LABEL, struct.pack("<I", INITIAL_LABEL)),
    ]
    if project_owner >= 0:
        controls.append((BASE_OWNER, bytes([project_owner])))

    # Distinct synthetic pointers let us identify the selected table entry.
    pointers = {INITIAL_LABEL: "unchanged"}
    for label, slot in LABELS.items():
        pointer = LABEL_TABLE + 0x1000 + slot * 4
        pointers[pointer] = label
        controls.append((LABEL_TABLE + slot * 4, struct.pack("<I", pointer)))

    selected = (values["defender"], values["attacker"])
    for vehicle_id, profile in enumerate(selected):
        if profile == "none":
            continue
        owner = 2 if vehicle_id == 0 else 1
        if profile == "wild_worms":
            owner, profile = 0, "mind_worms"
        prototype, triad, weapon, offense = PROFILES[profile]
        chassis, domain = TRIADS[triad]
        vehicle = bytearray(RECORD_SIZE)
        struct.pack_into("<hh", vehicle, 0, 1 + 2 * vehicle_id, 1)
        struct.pack_into("<h", vehicle, 10, prototype)
        vehicle[14] = owner
        controls.extend((
            (VEHICLES + vehicle_id * RECORD_SIZE, bytes(vehicle)),
            (PROTOTYPES + prototype * RECORD_SIZE + 36, bytes((chassis, weapon))),
            (WEAPON_OFFENSE + weapon * 16, struct.pack("<b", offense)),
            (CHASSIS_TRIAD + chassis * 144, bytes([domain])),
        ))

    output_range = (TERRAIN_LABEL, TERRAIN_LABEL + 4)
    factor, (raw_label,) = oracle.execute(
        ALGORITHM, (2, 1, 1, 0, -1 if values["attacker"] == "none" else 1),
        controls, function=FUNCTIONS[0],
        mutable=(output_range,), readback=(output_range,), allow_argument_writes=True,
    )
    label = struct.unpack("<I", raw_label)[0]
    if label not in pointers:
        raise ProbeError("unknown terrain display label")
    return {"factor_half_units": factor, "terrain_label": pointers[label]}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
