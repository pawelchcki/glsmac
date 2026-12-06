"""Observe the full original best_defender call and its ordered candidate visits."""

import struct
from typing import NamedTuple

import combat_original as basic
from combat import combat_artillery_original as artillery
from combat.combat_morale_original import BASE_TABLE, FACILITY_BIT
from combat.combat_psi_original import PSI_FACTOR
from combat.trace_runner import run_adapter
from economy.blocks import Blocks
from original import FACTION_STRIDE, IMAGE_BASE, MAP_FLAGS, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "combat_tactical.best_defender.v1"
BEST = ("best_defender", 0x005044D0, 0x00504A9B)
FUNCTIONS = (BEST, *artillery.FUNCTIONS, FACILITY_BIT, PSI_FACTOR,
             ("can_arty", 0x005C0DB0, 0x005C0E35),
             ("stack_check", 0x005B9580, 0x005B9BB8),
             ("speed_proto", 0x005C13B0, 0x005C1532),
             ("abs", 0x00644F3A, 0x00644F45),
             ("abil_index", 0x00581170, 0x00581187))
STACK = 0x01000000
RETURN = 0x02000000
ENTRY_SP = STACK + 0xF00
TARGET = (4, 4)
SOURCE = (2, 4)
SITES = ("land", "airbase", "land_base", "ocean", "sea_base", "bunker")
BASE_SITES = ("land_base", "sea_base")
CHASSIS = {"infantry": (0, 0, 1), "rover": (1, 0, 2), "foil": (3, 1, 4), "jet": (5, 2, 8)}
ABILITIES = {"artillery": 0x8000, "carrier": 0x80, "air_superiority": 0x20, "aaa": 0x100,
             "trance": 0x40000, "empath": 0x800, "jammer": 0x200}


class Profile(NamedTuple):
    chassis: str
    weapon: int
    armor: int
    ability: str = ""
    reactor: int = 1
    plan: int = 1


PROFILES = {
    "scout": Profile("infantry", 1, 1),
    "garrison": Profile("infantry", 1, 4),
    "line": Profile("infantry", 4, 2),
    "rover": Profile("rover", 6, 2),
    "artillery": Profile("infantry", 6, 1, "artillery"),
    "trance": Profile("infantry", 1, 2, "trance"),
    "empath": Profile("infantry", 4, 1, "empath"),
    "jammer": Profile("infantry", 1, 3, "jammer"),
    "aaa": Profile("infantry", 1, 3, "aaa"),
    "psi": Profile("infantry", -1, 1),
    "psi_armor": Profile("infantry", 2, -1),
    "foil": Profile("foil", 4, 3),
    "carrier": Profile("foil", 4, 3, "carrier", 2),
    "jet": Profile("jet", 6, 1),
    "fighter": Profile("jet", 6, 1, "air_superiority"),
    "fusion": Profile("infantry", 1, 4, reactor=2),
    "probe": Profile("rover", 0, 1, plan=11),
}

# These stack-local and register observations are read-only breakpoints.
VISIT = 0x005045A3
STRENGTH_RETURN = 0x00504751
SCORE_COMPARE = 0x00504A72
SELECTION = 0x00504A7C


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported defender contract")
    values = case["input"]
    _fields(values, {"attacker", "stack", "chain", "start", "site", "prefer_artillery"})
    stack = values["stack"]
    if not isinstance(stack, list) or not 1 <= len(stack) <= 3:
        raise ProtocolError("expected one to three defenders")
    for unit in (values["attacker"], *stack):
        _fields(unit, {"profile", "morale", "damage", "designated"})
        name = unit["profile"]
        if not isinstance(name, str) or name not in PROFILES:
            raise ProtocolError("unknown unit profile")
        _integer(unit["morale"], 0, 6, "morale")
        _integer(unit["damage"], 0, 10 * PROFILES[name].reactor - 1, "damage")
        if type(unit["designated"]) is not bool:
            raise ProtocolError("designated must be boolean")
    chain = values["chain"]
    if (not isinstance(chain, list) or any(type(i) is not int for i in chain)
            or sorted(chain) != list(range(1, len(stack) + 1))):
        raise ProtocolError("chain must contain every defender slot exactly once")
    _integer(values["start"], 1, len(stack), "start")
    if values["site"] not in SITES or type(values["prefer_artillery"]) is not bool:
        raise ProtocolError("unknown site or invalid artillery preference")
    return values


def word(value):
    return struct.pack("<i", value)


def fixture(image, values):
    units = [values["attacker"], *values["stack"]]
    chain = values["chain"]
    site = values["site"]
    tiles = bytearray((bytes((96, 64, 15, 1, 255, 0, 0, 255)) + bytes(36)) * 32)
    base = bytearray(308)
    if site in BASE_SITES:
        struct.pack_into("<hhB", base, 0, *TARGET, 2)
        base[6] = 4
    controls = {
        basic.MAP_DIMENSIONS: struct.pack("<ii", 8, 8), basic.MAP_HALF_WIDTH: word(4),
        MAP_FLAGS: word(1), basic.MAP_POINTER: word(basic.MAP_FIXTURE),
        0x009A64CC: word(int(site in BASE_SITES)), BASE_TABLE: base,
        0x009A64C8: word(len(units)), 0x009A6488: word(1), 0x009A64E8: word(6),
        0x009B90F8: word(artillery.LABEL_TABLE), 0x009B90DC: word(artillery.LABEL_POOL),
        0x009B90E4: word(16), artillery.LABEL_POOL: b"\0\0\0\0fixture\0" + bytes(5),
        artillery.LABEL_TABLE: word(artillery.LABEL_POOL + 4) * 2048,
        0x009AB66C: word(artillery.LABEL_POOL + 4),  # Empath Song ability name
        # No secret projects are built in the fixture.
        0x009A6514: word(-1) * 40,
        0x0094F358: bytes(89 * 44),  # no probe training technology flags
        RETURN: bytes(4),
    }
    # The original reads these neighborhood offsets and stack query switch entries.
    for address, length in ((0x0066EFBC, 100), (0x0066F440, 100), (0x005B9BC4, 4),
                            (0x005B9BD0, 4)):
        controls[address] = image[address - IMAGE_BASE:address - IMAGE_BASE + length]

    rules = bytearray(0xF0)
    fixed_rules = {
        0x00949738: 3, 0x0094979C: 3, 0x009497A0: 1, 0x009497A4: 1,
        0x009497A8: 2, 0x009497AC: 1, 0x009497B0: 1,
        0x009497B8: 25, 0x009497F4: 25, 0x009497FC: 50, 0x00949800: 50,
        0x00949804: 25, 0x00949808: 50, 0x0094980C: 100, 0x00949810: 50,
        0x00949814: 50, 0x00949818: 50, 0x0094981C: 100,
    }
    for address, value in fixed_rules.items():
        struct.pack_into("<i", rules, address - 0x00949738, value)
    controls[0x00949738] = rules
    for faction in (1, 2):
        controls[0x00946A50 + faction * basic.FACTION_RULE_STRIDE] = bytes(basic.FACTION_RULE_STRIDE)
        controls[0x0096C9E0 + faction * FACTION_STRIDE] = bytes(FACTION_STRIDE)
    for chassis_id, triad, speed in CHASSIS.values():
        controls[0x0094A378 + chassis_id * 144] = bytes((speed, triad, 0, 0, 1, 0))

    for slot, unit in enumerate(units):
        profile = PROFILES[unit["profile"]]
        owner = 2 if slot else 1
        pos = TARGET if slot else SOURCE
        tile = (pos[1] * 4 + pos[0] // 2) * 44
        sea = site in ("ocean", "sea_base") if slot else profile.chassis == "foil"
        tiles[tile] = 32 if sea else 96
        tiles[tile + 2] = tiles[tile + 7] = owner
        items = 2
        if slot:
            items |= {"airbase": 0x40000, "bunker": 0x800}.get(site, int(site in BASE_SITES))
        if profile.chassis != "jet":
            items |= 0x100000
        existing, = struct.unpack_from("<I", tiles, tile + 8)
        struct.pack_into("<I", tiles, tile + 8, existing | items)
        links = [-1, *chain, -1]
        previous, following = (-1, -1) if slot == 0 else (
            links[links.index(slot) - 1], links[links.index(slot) + 1])
        vehicle = bytearray(52)
        struct.pack_into("<hhI", vehicle, 0, *pos, 0x80 if unit["designated"] else 0)
        proto_id = 32 + slot
        struct.pack_into("<h", vehicle, 10, proto_id)
        vehicle[14], vehicle[16], vehicle[36] = owner, unit["damage"], unit["morale"]
        struct.pack_into("<hhh", vehicle, 46, -1, following, previous)
        controls[basic.VEHICLES + slot * 52] = vehicle
        proto = bytearray(52)
        struct.pack_into("<I", proto, 32, ABILITIES.get(profile.ability, 0))
        chassis_id = CHASSIS[profile.chassis][0]
        proto[36:40] = bytes((chassis_id, slot, slot, profile.reactor))
        proto[42] = profile.plan
        controls[basic.PROTOTYPES + proto_id * 52] = proto
        controls[basic.WEAPON_OFFENSE + 16 * slot] = struct.pack("<bBB", profile.weapon, 0,
                                                                  11 if profile.plan == 11 else 0)
        controls[basic.ARMOR_DEFENSE + 16 * slot] = struct.pack("<b", profile.armor)
    controls[basic.MAP_FIXTURE] = tiles

    stack = bytearray(0x1000)
    struct.pack_into("<4I", stack, ENTRY_SP - STACK, RETURN, values["start"], 0,
                     int(values["prefer_artillery"]))
    controls[STACK] = stack
    scratch = [(basic.COMBAT_MORALE, 8), (artillery.BATTLE_STATE, 16),
               (artillery.DISPLAY_TEXT, 640), (artillery.DISPLAY_PERCENT, 32),
               (artillery.TERRAIN_LABEL, 4), (0x0090EA04, 4)]
    for address, length in scratch:
        controls[address] = bytes(length)
    mutable = [(address, address + length) for address, length in scratch]
    mutable.append((STACK, STACK + len(stack)))
    return tuple(controls.items()), mutable


def observe(oracle, values):
    controls, mutable = fixture(oracle.image, values)
    machine = Blocks(oracle.image, [entry[1:] for entry in FUNCTIONS], controls, mutable)
    visits = []

    def checkpoint(_cpu, address, _size, _data):
        frame = machine.reg("ebp")
        if address == VISIT:
            visits.append({"vehicle": machine.reg("ebx"), "strengths": None, "score": None,
                           "leader": None})
        elif address == STRENGTH_RETURN:
            visits[-1]["strengths"] = [machine.i32(frame - 0x20), machine.i32(frame - 0x18)]
        elif address == SCORE_COMPARE:
            visits[-1]["score"] = struct.unpack("<i", struct.pack("<I", machine.reg("esi")))[0]
        elif address == SELECTION:
            visits[-1]["leader"] = machine.i32(frame - 0x14)

    for address in (VISIT, STRENGTH_RETURN, SCORE_COMPARE, SELECTION):
        machine.cpu.hook_add(machine.uc.UC_HOOK_CODE, checkpoint, begin=address, end=address)
    machine.run(BEST[1], RETURN, {"esp": ENTRY_SP})
    if machine.reg("esp") != ENTRY_SP + 4:
        raise ProbeError("best_defender returned with unexpected stack state")
    return {"selected": machine.reg("eax"), "visits": visits}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
