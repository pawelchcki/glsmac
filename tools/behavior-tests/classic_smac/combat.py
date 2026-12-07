"""Observe Classic conventional strength, base morale, strategic psi and terrain defense."""

import struct

from classic_smac.runtime import run
from combat import combat_morale_original as morale_contract
from combat import combat_psi_original as psi_contract
from combat import combat_terrain_original as terrain_contract
import combat_original as strength_contract
from original import ProbeError
from protocol import ProtocolError


BASIC = strength_contract.ALGORITHM
MORALE = morale_contract.ALGORITHM
PSI = psi_contract.ALGORITHM
TERRAIN = terrain_contract.ALGORITHM

VEHICLES = 0x9951B0
PROTOTYPES = 0x9B01E8
RECORD_SIZE = 52
WEAPON_OFFENSE = 0x9B6FB0
ARMOR_DEFENSE = 0x9B6F10
CHASSIS_TRIAD = 0x9B7141
INFANTRY_CHASSIS_MISSILE = 0x9B7145
BASE_OWNER = 0x96F1B4
BASE_STRIDE = 304
BASE_FACILITIES = 0x96F23C
FACTION_STRIDE = 0x20BC
FACTION_RULE_STRIDE = 0x59C
FACTION_RULE_MORALE = 0x95A9A0
FACTION_RULE_FLAGS = 0x95A9D0
FACTION_PSI = 0x95A9C4
SOCIAL_MORALE = 0x95D430
PENDING_SOCIAL_MORALE = 0x95D404
COMBAT_MORALE = 0x91F2F4
MAP_DIMENSIONS = 0x9B8AF8
MAP_HALF_WIDTH = 0x6AEF44
MAP_POINTER = 0x9B9594
MAP_FIXTURE = 0x9C9000  # Synthetic eight-tile array.
TERRAIN_LABEL = 0x91F300
LABEL_TABLE_POINTER = 0x9C15B8
LABEL_TABLE = 0x9C6000  # Synthetic display table and marker pointers.
INITIAL_LABEL = LABEL_TABLE + 0x2000
LABELS = {"rocky": 91, "forest": 291, "fungus": 338}

PSI_WEAPON_ID = 12
PSI_ARMOR_ID = 9
LAND_PSI_OFFENSE = 0x9BA48C
LAND_PSI_DEFENSE = 0x9BA498
ENEMY_BEST_WEAPON = 0x95D9D0
PROJECT_SLOTS = {
    "command_nexus": 0x95A020, "maritime_control_center": 0x95A044,
    "cyborg_factory": 0x95A060, "xenoempathy_dome": 0x95A03C,
    "pholus_mutagen": 0x95A05C, "voice_of_planet": 0x95A098,
    "dream_twister": 0x95A068, "neural_amplifier": 0x95A040,
}
FACILITIES = {
    "childrens_creche": 2, "biology_lab": 9, "command_center": 27, "naval_yard": 28,
    "aerospace_complex": 29, "bioenhancement_center": 30, "centauri_preserve": 31,
    "temple_of_planet": 32,
}
HOST_BASES = {"own": 3, "rival": 4}

OFFENSE = ("get_basic_offense", 0x515EC0, 0x5160C1)
DEFENSE = ("get_basic_defense", 0x5160D0, 0x516309)
BASIC_DEPENDENCIES = (
    ("base_at", 0x4F9320, 0x4F944C), ("morale_veh", 0x5D8F50, 0x5D91BF),
    ("offense_proto", 0x5D91C0, 0x5D92E2), ("armor_proto", 0x5D92F0, 0x5D93F3),
)
BASE_MORALE = ("morale_mod", 0x4FBC90, 0x4FBE4D)
BREED = ("breed_mod", 0x4FBE50, 0x4FBFD5)
WORM = ("worm_mod", 0x4FBFE0, 0x4FC13F)
FACILITY_QUERY = ("has_fac", 0x421D20, 0x421D96)
FACILITY_BIT = ("facility bitfield", 0x51FC50, 0x51FC76)
WEAPON_STRATEGY = ("weap_strat", 0x592D30, 0x592D7C)
ARMOR_STRATEGY = ("arm_strat", 0x592CE0, 0x592D2C)
PSI_FACTOR = ("psi_factor", 0x515E10, 0x515EB8)
TERRAIN_DEFENSE = ("defense_value", 0x515AB0, 0x515D47)
FUNCTIONS = {
    BASIC: (OFFENSE, DEFENSE, *BASIC_DEPENDENCIES),
    MORALE: (BASE_MORALE, BREED, WORM, FACILITY_BIT, FACILITY_QUERY),
    PSI: (WEAPON_STRATEGY, ARMOR_STRATEGY, PSI_FACTOR),
    TERRAIN: (TERRAIN_DEFENSE,),
}


def validate(algorithm, values):
    case = {"algorithm": algorithm, "input": values}
    if algorithm == BASIC:
        units = strength_contract.validate_case(case)
        if any(unit["abilities"] for unit in units):
            raise ProtocolError("Classic strength fixtures require ordinary infantry")
    elif algorithm == MORALE:
        morale_contract.validate_case(case)
        if set(values["facilities"]) - FACILITIES.keys() or values["projects"].keys() - PROJECT_SLOTS.keys():
            raise ProtocolError("Classic base fixture includes expansion-only facilities or projects")
    elif algorithm == PSI:
        psi_contract.validate_case(case)
    elif algorithm == TERRAIN:
        terrain_contract.validate_case(case)
    else:
        raise ProtocolError(f"unknown combat contract: {algorithm}")


def basic_fixture(units):
    """Initialize only the declared vehicles, tile fields and table slices."""
    # Every tile has stock lowland altitude, no improvements or bases.
    tile = bytes((96, 64, 15, 1, 255, 0, 0, 255)) + bytes(36)
    tiles = bytearray(tile * 8)
    for index, unit in enumerate(units):
        offset = index * len(tile)
        tiles[offset + 2] = unit["owner"]
        struct.pack_into("<I", tiles, offset + 8, 2)  # vehicle present
    controls = [
        (MAP_DIMENSIONS, struct.pack("<ii", 4, 4)),
        (MAP_HALF_WIDTH, struct.pack("<i", 2)),
        (MAP_POINTER, struct.pack("<I", MAP_FIXTURE)),
        (MAP_FIXTURE, bytes(tiles)),
        (INFANTRY_CHASSIS_MISSILE, bytes(1)),
    ]
    units_by_owner = {unit["owner"]: unit for unit in units}
    for owner in range(1, 8):
        unit = units_by_owner.get(owner, {})
        controls.extend((
            (SOCIAL_MORALE + owner * FACTION_STRIDE, struct.pack("<i", unit.get("social_morale", 0))),
            (FACTION_RULE_MORALE + owner * FACTION_RULE_STRIDE, struct.pack("<i", unit.get("faction_morale", 0))),
            (FACTION_RULE_FLAGS + owner * FACTION_RULE_STRIDE, bytes(4)),
        ))
    for index, unit in enumerate(units):
        prototype_id = index + 2
        vehicle = bytearray(RECORD_SIZE)
        struct.pack_into("<hh", vehicle, 0, index * 2, 0)
        struct.pack_into("<h", vehicle, 10, prototype_id)
        vehicle[14] = unit["owner"]
        vehicle[16] = unit["damage"]
        vehicle[36] = unit["unit_morale"]
        struct.pack_into("<hhh", vehicle, 46, -1, -1, -1)

        prototype = bytearray(RECORD_SIZE)
        prototype[36:40] = bytes((0, index, index, 1))  # infantry, weapon, armor, reactor
        prototype[42] = 1  # conventional combat plan
        controls.extend((
            (VEHICLES + RECORD_SIZE * index, bytes(vehicle)),
            (PROTOTYPES + RECORD_SIZE * prototype_id, bytes(prototype)),
            (WEAPON_OFFENSE + 16 * index, bytes((unit["weapon_offense"], 0, 0))),
            (ARMOR_DEFENSE + 16 * index, bytes((unit["armor_defense"],))),
        ))
    return tuple(controls)


def basic_strengths(oracle, values):
    controls = basic_fixture(values["units"])
    morale = struct.pack("<ii", -1, -1)
    checkpoints = []
    for attacker, defender in ((0, 1), (1, 0)):
        for mode, actor, other, scratch_slot in (
            ("offense", attacker, defender, 0),
            ("defense", defender, attacker, 1),
        ):
            arguments = (actor, other, 0, 0)
            if mode == "offense":
                arguments += (0,)
            mutable = COMBAT_MORALE + scratch_slot * 4
            result, (morale,) = oracle.execute(
                BASIC, arguments, controls + ((COMBAT_MORALE, morale),),
                function=OFFENSE if mode == "offense" else DEFENSE,
                dependencies=tuple(fn[1:] for fn in BASIC_DEPENDENCIES),
                mutable=((mutable, mutable + 4),),
                readback=((COMBAT_MORALE, COMBAT_MORALE + 8),),
                allow_argument_writes=True,
            )
            checkpoints.append({
                "kind": mode, "actor": actor, "other": other, "strength": result,
                "morale_output": list(struct.unpack("<ii", morale)),
            })
    return {"checkpoints": checkpoints}


def morale_fixture(values):
    owner = values["faction_id"]
    base = values["base_slot"] * BASE_STRIDE
    facility_bits = bytearray(16)
    for name in values["facilities"]:
        field = FACILITIES[name]
        facility_bits[field // 8] |= 1 << (field % 8)
    controls = [
        (base + BASE_OWNER, bytes([owner])),
        (base + BASE_FACILITIES, bytes(facility_bits)),
        (BASE_OWNER + HOST_BASES["own"] * BASE_STRIDE, bytes([owner])),
        (BASE_OWNER + HOST_BASES["rival"] * BASE_STRIDE, bytes([owner % 7 + 1])),
        (PENDING_SOCIAL_MORALE + owner * FACTION_STRIDE, struct.pack("<i", values["pending_morale"])),
        (FACTION_PSI + owner * FACTION_RULE_STRIDE, struct.pack("<i", values["faction_psi"])),
    ]
    for name, address in PROJECT_SLOTS.items():
        host = values["projects"].get(name)
        controls.append((address, struct.pack("<i", HOST_BASES[host] if host else -1)))
    return tuple(controls)


def base_morale(oracle, values):
    controls = morale_fixture(values)
    arguments = (values["base_slot"], values["faction_id"])
    facility_bit = FACILITY_BIT[1:]
    training = {
        label: oracle.execute(MORALE, arguments + (triad,), controls, function=BASE_MORALE,
                              dependencies=(facility_bit,), allow_argument_writes=True)
        for triad, label in enumerate(("land", "sea", "air"))
    }
    return {
        "conventional": training,
        "breeding_modifier": oracle.execute(MORALE, arguments, controls, function=BREED,
                                           dependencies=(facility_bit,), allow_argument_writes=True),
        "native_lifecycle_modifier": oracle.execute(MORALE, arguments, controls, function=WORM,
                                                   dependencies=(FACILITY_QUERY[1:], facility_bit)),
    }


def strategic_psi(oracle, values):
    faction = values["faction"]
    fixture = [
        (WEAPON_OFFENSE + 16 * PSI_WEAPON_ID, struct.pack("<b", -1)),
        (ARMOR_DEFENSE + 16 * PSI_ARMOR_ID, struct.pack("<b", -1)),
        (LAND_PSI_OFFENSE, struct.pack("<i", values["land_psi_offense"])),
        (LAND_PSI_DEFENSE, struct.pack("<i", values["land_psi_defense"])),
        (ENEMY_BEST_WEAPON + FACTION_STRIDE * faction,
         struct.pack("<ii", values["enemy_best_weapon"], values["enemy_best_armor"])),
        (FACTION_PSI + FACTION_RULE_STRIDE * faction, struct.pack("<i", values["faction_psi_percent"])),
    ]
    for name, base_id in (("dream_twister", 0), ("neural_amplifier", 3)):
        project = PROJECT_SLOTS[name]
        owner = values[name + "_owner"]
        fixture.append((project, struct.pack("<i", -1 if owner is None else base_id)))
        if owner is not None:
            fixture.append((BASE_OWNER + BASE_STRIDE * base_id, bytes([owner])))

    return {
        label: oracle.execute(PSI, (component_id, faction), fixture, function=function,
                              dependencies=(PSI_FACTOR[1:],))
        for label, component_id, function in (
            ("weapon_score", PSI_WEAPON_ID, WEAPON_STRATEGY),
            ("armor_score", PSI_ARMOR_ID, ARMOR_STRATEGY),
        )
    }


def terrain(oracle, values):
    # The target is (1, 1) on a four-column staggered map, away from record zero.
    tiles = bytearray(8 * 44)
    target = 2 * 44
    tiles[target] = values["altitude"] << 5
    tiles[target + 2] = 2  # defender's tile occupancy owner
    tiles[target + 5] = values["rockiness"] << 6
    items = 2 | terrain_contract.SURFACES[values["surface"]] | terrain_contract.FEATURES[values["feature"]]
    struct.pack_into("<I", tiles, target + 8, items)
    project_owner = values["pholus_owner"]
    controls = [
        (MAP_HALF_WIDTH, struct.pack("<i", 2)), (MAP_POINTER, struct.pack("<I", MAP_FIXTURE)),
        (MAP_FIXTURE, bytes(tiles)), (PROJECT_SLOTS["pholus_mutagen"], struct.pack("<i", 0 if project_owner >= 0 else -1)),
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
        prototype, triad, weapon, offense = terrain_contract.PROFILES[profile]
        chassis, domain = terrain_contract.TRIADS[triad]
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
        TERRAIN, (2, 1, 1, 0, -1 if values["attacker"] == "none" else 1),
        controls, function=TERRAIN_DEFENSE,
        mutable=(output_range,), readback=(output_range,), allow_argument_writes=True,
    )
    label = struct.unpack("<I", raw_label)[0]
    if label not in pointers:
        raise ProbeError("unknown terrain display label")
    return {"factor_half_units": factor, "terrain_label": pointers[label]}


def probe(oracle, algorithm, values):
    functions = {BASIC: basic_strengths, MORALE: base_morale, PSI: strategic_psi, TERRAIN: terrain}
    return functions[algorithm](oracle, values)


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate))
