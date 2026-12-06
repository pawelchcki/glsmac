"""Observe Classic artillery strength and native combat display fields."""
import struct

from classic_smac import combat as basic
from classic_smac.core import word
from classic_smac.runtime import IMAGE_BASE
from combat.combat_artillery_original import ALGORITHM as ARTILLERY, LABELS, SENSOR_POSITIONS
from original import ProbeError

BATTLE = ("battle_compute", 0x516390, 0x5187D3)
DEPENDENCIES = (basic.OFFENSE, basic.DEFENSE, *basic.BASIC_DEPENDENCIES,
                basic.TERRAIN_DEFENSE, ("has_abil", 0x5D6310, 0x5D6330),
                ("base_find", 0x4F9450, 0x4F9519), ("whose_territory", 0x4F97A0, 0x4F9851),
                ("label lookup", 0x62E860, 0x62E87B))
MAP_FLAGS = 0x9B8B14
LABEL_TABLE, LABEL_POOL, STRENGTHS = 0x9F1000, 0x9F3000, 0x9F4000
BATTLE_STATE = 0x91F2EC
DISPLAY_TEXT, DISPLAY_PERCENT = 0x91F06C, 0x91F04C
OUTPUTS = ((STRENGTHS, 8), (BATTLE_STATE, 16), (DISPLAY_TEXT, 640),
           (DISPLAY_PERCENT, 32), (basic.TERRAIN_LABEL, 4))


def fixture(image, values):
    units = []
    for owner, role in enumerate(("attacker", "defender"), start=1):
        unit = values[role]
        units.append(dict(owner=owner, weapon_offense=unit["weapon"], armor_defense=unit["armor"],
                          unit_morale=unit["morale"], social_morale=0, faction_morale=0,
                          damage=0, abilities=[]))
    controls = dict(basic.basic_fixture(units))
    controls[basic.MAP_DIMENSIONS] = struct.pack("<ii", 8, 8)
    controls[basic.MAP_HALF_WIDTH] = word(4)
    controls[MAP_FLAGS] = word(1)  # flat (no horizontal wrap)
    tiles = bytearray(controls[basic.MAP_FIXTURE][:44] * 32)
    for index in range(32):
        tiles[index*44 + 2] = 15
        struct.pack_into("<I", tiles, index*44 + 8, 0)
    for index, role in enumerate(("attacker", "defender")):
        unit = values[role]
        sea = unit["triad"] == "sea"
        chassis = 3 if sea else 0
        controls[basic.CHASSIS_TRIAD + chassis * 144] = bytes((sea, 0, 0, 0, 0))
        prototype_slot = basic.PROTOTYPES + (index + 2) * basic.RECORD_SIZE
        prototype = bytearray(controls[prototype_slot])
        prototype[36] = chassis
        if not sea and (index == 0 or values["mode"] == "duel"):
            struct.pack_into("<I", prototype, 32, 0x8000)  # Heavy Artillery
        controls[prototype_slot] = bytes(prototype)
        controls[basic.FACTION_PSI + (index + 1) * basic.FACTION_RULE_STRIDE] = word(0)
        tile = index * 44
        tiles[tile] = unit["altitude"] << 5
        tiles[tile + 2] = index + 1
        struct.pack_into("<I", tiles, tile + 8, 2 | (0x800 if index and values["bunker"] else 0))
    if values["sensor"] != "none":
        x, y = SENSOR_POSITIONS[values["sensor"]]
        tile = (4*y + x//2) * 44
        tiles[tile + 7] = 2  # defender territory
        items, = struct.unpack_from("<I", tiles, tile + 8)
        struct.pack_into("<I", tiles, tile + 8, items | 0x80000000)
    controls[basic.MAP_FIXTURE] = bytes(tiles)

    controls[0x959FD4] = word(0)   # zero bases
    controls[basic.PROJECT_SLOTS["pholus_mutagen"]] = word(-1)  # no Pholus Mutagen
    # Neutralize unrelated combat rules. Each declared percentage is a separate
    # rules-field fixture. Chassis, weapon and armor tables only cover these units.
    for address in range(0x9BA4A8, 0x9BA518, 4):
        controls[address] = word(0)
    controls[0x9BA4DC] = word(values["land_guns_percent"])
    controls[0x9BA4E0] = word(values["altitude_percent"])
    controls[0x9BA510] = word(values["sensor_percent"])
    for start in (0x690D14, 0x691198):
        offset = start - IMAGE_BASE
        controls[start] = image[offset:offset + 25 * 4]  # original neighborhood offsets

    pool = bytearray(4)
    for slot, token in LABELS.items():
        controls[LABEL_TABLE + slot*4] = word(LABEL_POOL + len(pool))
        pool.extend(token.encode("ascii") + b"\0")
        pool.extend(bytes(-len(pool) % 4))
    controls[basic.LABEL_TABLE_POINTER] = word(LABEL_TABLE)
    controls[0x9C159C] = word(LABEL_POOL)
    controls[0x9C15A4] = word(len(pool))
    controls[LABEL_POOL] = bytes(pool)
    for address, size in OUTPUTS:
        controls[address] = b"\xff" * size
    return tuple(controls.items())


def artillery(oracle, values):
    ranges = tuple((start, start + size) for start, size in OUTPUTS)
    mode = 3 if values["mode"] == "duel" else 1
    _, outputs = oracle.execute(
        ARTILLERY, (0, 1, STRENGTHS, STRENGTHS + 4, mode), fixture(oracle.image, values),
        function=BATTLE, dependencies=tuple(fn[1:] for fn in DEPENDENCIES),
        mutable=ranges, readback=ranges, allow_argument_writes=True, instruction_limit=5000,
    )
    strengths, state, labels, percentages, terrain = outputs
    counts_and_state = struct.unpack("<4i", state)
    counts = counts_and_state[:2]
    modifiers = {}
    for side, count in zip(("attacker", "defender"), counts, strict=True):
        if not 0 <= count <= 4:
            raise ProbeError("invalid native modifier count")
        first = 0 if side == "attacker" else 4
        entries = []
        for slot in range(first, first + count):
            token = labels[slot*80:(slot+1)*80].partition(b"\0")[0].decode("ascii")
            if token not in LABELS.values():
                raise ProbeError("unexpected synthetic modifier label")
            percent, = struct.unpack_from("<i", percentages, slot*4)
            entries.append({"label": token, "percent": percent})
        modifiers[side] = entries
    # The only terrain name selected on the clear-land branch is the supplied
    # slot-91 token. Resolve the observed pointer, preserving an untouched slot.
    terrain_pointer, = struct.unpack("<i", terrain)
    if terrain_pointer not in (-1, LABEL_POOL + 4):
        raise ProbeError("unexpected native terrain label pointer")
    return {"strengths": list(struct.unpack("<ii", strengths)),
            "morale": list(counts_and_state[2:]),
            "modifiers": modifiers,
            "terrain_label": None if terrain_pointer == -1 else LABELS[91]}
