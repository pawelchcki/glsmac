"""Classic SMAC artillery, interception, adjacent movement and design cost probes."""
import struct

from classic_smac import combat as basic, core
from classic_smac.core import word
from classic_smac.runtime import IMAGE_BASE, run
from classic_smac_deep.artillery import ARTILLERY, BATTLE, DEPENDENCIES, artillery
from classic_smac_deep.interception import INTERCEPT, INTERCEPT_FUNCTIONS, interception
from combat import combat_artillery_original, combat_interception_original
from original import PROTOTYPE_BASE_COST
from protocol import ProtocolError
from world_rules import world_design_costs_original as design, world_movement_original as movement

PROTOTYPE, UPGRADE = design.PROTOTYPE, design.UPGRADE
COST_SWITCH_TABLE, COST_SWITCH_SIZE = 0x5BD48C, 7 * 4
MOVEMENT_FUNCTIONS = (("hex_cost", 0x5AAAD0, 0x5AADF2),
                      ("has_abil", 0x5D6310, 0x5D6330),
                      ("proto_speed", 0x5D9400, 0x5D9527))
FUNCTIONS = {ARTILLERY: (BATTLE, *DEPENDENCIES), INTERCEPT: INTERCEPT_FUNCTIONS,
             movement.ALGORITHM: MOVEMENT_FUNCTIONS, PROTOTYPE: core.FUNCTIONS[PROTOTYPE_BASE_COST],
             UPGRADE: (("upgrade_cost", 0x504EB0, 0x504FDD),)}


def validate(algorithm, values):
    case = {"algorithm": algorithm, "input": values}
    if algorithm == ARTILLERY:
        combat_artillery_original.validate_case(case)
    elif algorithm == INTERCEPT:
        combat_interception_original.validate_case(case)
    elif algorithm == movement.ALGORITHM:
        movement.validate_case(case)
    elif algorithm in (PROTOTYPE, UPGRADE):
        design.validate_case(case)
        if algorithm == PROTOTYPE:
            core.validate(PROTOTYPE_BASE_COST, values["components"])
            if any(row["slot"] >= 24 for row in values["abilities"]):
                raise ProtocolError("ability outside the Classic 24-slot table")
    else:
        raise ProtocolError("unknown Classic combat/world algorithm")


def movement_cost(oracle, d):
    src, dst = movement.STEPS[d["step"]]
    chassis, slot = d["chassis"], d["unit_slot"]
    tiles = bytearray(44 * 16)
    for (x, y), tile in ((src, d["source"]), (dst, d["destination"])):
        offset = 44 * (4 * y + x // 2)
        tiles[offset] = tile["altitude"] << 5
        tiles[offset + 5] = tile["rockiness"] << 6
        struct.pack_into("<I", tiles, offset + 8, sum(movement.ITEMS[item] for item in tile["items"]))
    unit = bytearray(11)
    struct.pack_into("<I", unit, 0, 0x400 if d["antigrav"] else 0)
    unit[4:8] = bytes([chassis, 0, 0, 1])
    unit[10] = d["plan"]
    fixture = (
        (basic.MAP_DIMENSIONS, word(8)), (basic.MAP_HALF_WIDTH, word(4)), (0x9B8B14, bytes(1)),
        (basic.MAP_POINTER, struct.pack("<I", 0x9F0000)), (0x9F0000, bytes(tiles)),
        ((basic.PROTOTYPES + 32) + 52 * slot, bytes(unit)),
        (0x9B7140 + 144 * chassis, bytes((d["chassis_speed"], movement.TRIADS[chassis]))),
        (basic.WEAPON_OFFENSE, bytes((d["offense"] & 255, 0, 0))),
        (0x9BA428, struct.pack("<i", d["road_rate"])),
        (0x95D43C + basic.FACTION_STRIDE * d["faction"], struct.pack("<i", d["planet"])),
        (basic.PROJECT_SLOTS["xenoempathy_dome"], struct.pack("<i", -1 if d["xeno_owner"] == -1 else 0)),
        (basic.BASE_OWNER, bytes((max(0, d["xeno_owner"]),))),
    )
    cost = oracle.execute(movement.ALGORITHM, (slot, d["faction"], *src, *dst, int(d["toggle"])), fixture,
                          function=MOVEMENT_FUNCTIONS[0],
                          dependencies=[fn[1:] for fn in MOVEMENT_FUNCTIONS[1:]])
    return {"movement_subunits": cost}


def prototype_rows(oracle, data):
    components = data["components"]
    fixture = [
        (basic.CHASSIS_TRIAD + 144 * components["chassis_id"],
         bytes((components["triad"], 0, 0, components["chassis_cost"], components["missile"]))),
        (basic.WEAPON_OFFENSE + 16 * components["weapon_id"],
         bytes((components["offense"] & 255, 0, components["weapon_mode"], components["weapon_cost"]))),
        (basic.ARMOR_DEFENSE + 2 + 16 * components["armor_id"], bytes((components["armor_cost"],))),
    ]
    offset = COST_SWITCH_TABLE - IMAGE_BASE
    # The original reads these seven dispatch entries from its own verified image.
    fixture.append((COST_SWITCH_TABLE, oracle.image[offset:offset + COST_SWITCH_SIZE]))
    mask = 0
    for ability in data["abilities"]:
        mask |= 1 << ability["slot"]
        address = 0x9B6C68 + ability["slot"] * 28
        fixture.extend(((address + 12, struct.pack("<i", ability["cost_code"])),
                        (address + 20, struct.pack("<I", 0x400 if ability["land_surcharge"] else 0))))
    args = (components["chassis_id"], components["weapon_id"], components["armor_id"],
            mask, components["reactor"])
    return {"rows": oracle.execute(PROTOTYPE, args, fixture, function=FUNCTIONS[PROTOTYPE][0],
                                   allow_argument_writes=True)}


def upgrade_energy(oracle, data):
    fixture = []
    for role, chassis_id, weapon_id, armor_id in (("source", 0, 0, 0), ("target", 8, 20, 9)):
        design = data[role]
        address = basic.PROTOTYPES + basic.RECORD_SIZE * design["design_id"]
        fixture.extend(((address + 36, bytes((chassis_id, weapon_id, armor_id))),
                        (0x9B7140 + 144 * chassis_id, bytes((design["chassis_speed"],))),
                        ((basic.WEAPON_OFFENSE + 3) + 16 * weapon_id, bytes((design["weapon_cost"],))),
                        ((basic.ARMOR_DEFENSE + 2) + 16 * armor_id, bytes((design["armor_cost"],)))))
        if role == "target":
            fixture.extend(((address + 41, bytes((design["stored_rows"],))),
                            (address + 48, bytes((4 if design["prototyped"] else 0,)))))
    project = data["nano_factory"]
    base_id = -1 if project is None else project["base_id"]
    fixture.append((0x95A074, struct.pack("<i", base_id)))
    if project is not None:
        fixture.append((basic.BASE_OWNER + basic.BASE_STRIDE * base_id, bytes((project["owner"],))))
    args = (data["faction_id"], data["target"]["design_id"], data["source"]["design_id"])
    tens = oracle.execute(UPGRADE, args, fixture, function=FUNCTIONS[UPGRADE][0],
                          allow_argument_writes=True)
    return {"energy_credits": 10 * tens}



def probe(oracle, algorithm, values):
    handlers = {ARTILLERY: artillery, INTERCEPT: interception, movement.ALGORITHM: movement_cost,
                PROTOTYPE: prototype_rows, UPGRADE: upgrade_energy}
    return handlers[algorithm](oracle, values)


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate))
