"""Observe Classic best_defender and its ordered candidate visits."""
import struct

from classic_smac import combat as basic
from classic_smac.core import FACTIONS, TECH_TABLE, word
from classic_smac.runtime import IMAGE_BASE, run
from classic_smac_combat import strength_original as strength
from classic_smac_deep import artillery
from combat_tactical.defender_original import (
    ABILITIES, ALGORITHM, BASE_SITES, CHASSIS, PROFILES, SOURCE, TARGET, validate_case,
)
from economy.blocks import Blocks
from original import ProbeError

BEST = ("best_defender", 0x5187E0, 0x518DD1)
FUNCTIONS = (BEST, *strength.FUNCTIONS, ("can_arty", 0x5D8ED0, 0x5D8F46),
             ("stack_check", 0x5D0C40, 0x5D1262))
VISIT = 0x5188B9
STRENGTH_RETURN = 0x518A6D
SCORE_COMPARE = 0x518DA2
SELECTION = 0x518DAE
STACK = 0x01000000
RETURN = 0x02000000
ENTRY_SP = STACK + 0xF00


def validate(algorithm, values):
    validate_case({"algorithm": algorithm, "input": values})


def fixture(image, values):
    units = [values["attacker"], *values["stack"]]
    chain = values["chain"]
    site = values["site"]
    tiles = bytearray((bytes((96, 64, 15, 1, 255, 0, 0, 255)) + bytes(36)) * 32)
    base = bytearray(basic.BASE_STRIDE)
    if site in BASE_SITES:
        struct.pack_into("<hhB", base, 0, *TARGET, 2)
        base[6] = 4
    controls = {
        basic.MAP_DIMENSIONS: struct.pack("<ii", 8, 8), basic.MAP_HALF_WIDTH: word(4),
        artillery.MAP_FLAGS: word(1), basic.MAP_POINTER: word(basic.MAP_FIXTURE),
        0x959FD4: word(int(site in BASE_SITES)), strength.BASE_TABLE: base,
        0x959FD0: word(len(units)), 0x959FF0: word(6),
        0x9C15B8: word(artillery.LABEL_TABLE), 0x9C159C: word(artillery.LABEL_POOL),
        0x9C15A4: word(16), artillery.LABEL_POOL: b"\0\0\0\0fixture\0" + bytes(5),
        artillery.LABEL_TABLE: word(artillery.LABEL_POOL + 4) * 2048,
        0x9B6D9C: word(artillery.LABEL_POOL + 4),  # Empath Song ability name
        # No secret projects are built in the fixture.
        0x95A01C: word(-1) * 33,
        TECH_TABLE: bytes(89 * 44),  # no probe training technology flags
        RETURN: bytes(4),
    }
    # The original reads these neighborhood offsets and stack query switch entries.
    for address, length in ((0x690D14, 100), (0x691198, 100), (0x5D1270, 4),
                            (0x5D127C, 4)):
        controls[address] = image[address - IMAGE_BASE:address - IMAGE_BASE + length]

    rules = bytearray(0xF0)
    fixed_rules = {
        0x9BA428: 3, 0x9BA48C: 3, 0x9BA490: 1, 0x9BA494: 1,
        0x9BA498: 2, 0x9BA49C: 1, 0x9BA4A0: 1,
        0x9BA4A8: 25, 0x9BA4E4: 25, 0x9BA4EC: 50, 0x9BA4F0: 50,
        0x9BA4F4: 25, 0x9BA4F8: 50, 0x9BA4FC: 100, 0x9BA500: 50,
        0x9BA504: 50, 0x9BA508: 50, 0x9BA50C: 100,
    }
    for address, value in fixed_rules.items():
        struct.pack_into("<i", rules, address - 0x9BA428, value)
    controls[0x9BA428] = rules
    for faction in (1, 2):
        controls[0x95A4C8 + faction * basic.FACTION_RULE_STRIDE] = bytes(basic.FACTION_RULE_STRIDE)
        controls[FACTIONS + faction * basic.FACTION_STRIDE] = bytes(basic.FACTION_STRIDE)
    for chassis_id, triad, speed in CHASSIS.values():
        controls[basic.CHASSIS_TRIAD - 1 + chassis_id * 144] = bytes((speed, triad, 0, 0, 1, 0))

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
    scratch = [(artillery.BATTLE_STATE, 16),
               (artillery.DISPLAY_TEXT, 640), (artillery.DISPLAY_PERCENT, 32),
               (basic.TERRAIN_LABEL, 4)]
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
        sp = machine.reg("esp")
        if address == VISIT:
            visits.append({"vehicle": machine.reg("esi"), "strengths": None, "score": None,
                           "leader": None})
        elif address == STRENGTH_RETURN:
            visits[-1]["strengths"] = [machine.i32(sp + 0x48), machine.i32(sp + 0x30)]
        elif address == SCORE_COMPARE:
            visits[-1]["score"] = struct.unpack("<i", struct.pack("<I", machine.reg("esi")))[0]
        elif address == SELECTION:
            visits[-1]["leader"] = machine.i32(sp + 0x18)

    for address in (VISIT, STRENGTH_RETURN, SCORE_COMPARE, SELECTION):
        machine.cpu.hook_add(machine.uc.UC_HOOK_CODE, checkpoint, begin=address, end=address)
    machine.run(BEST[1], RETURN, {"esp": ENTRY_SP})
    if machine.reg("esp") != ENTRY_SP + 4:
        raise ProbeError("best_defender returned with unexpected stack state")
    return {"selected": machine.reg("eax"), "visits": visits}


if __name__ == "__main__":
    raise SystemExit(run(lambda oracle, algorithm, values: observe(oracle, values),
                         {ALGORITHM: FUNCTIONS}, validate))
