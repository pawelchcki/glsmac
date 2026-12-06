"""Observe conventional bombardment and artillery duels on a synthetic flat map."""

import struct

from combat.trace_runner import run_adapter
import combat_original as basic
from original import IMAGE_BASE, MAP_FLAGS, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "combat.artillery_strengths.v1"
BATTLE = ("battle_compute", 0x00501DA0, 0x005044C4)
DEPENDENCIES = (
    *basic.FUNCTIONS.values(),
    *((name, *bounds) for name, bounds in basic.DEPENDENCIES.items()),
    ("defense_value", 0x005010C0, 0x0050134F),
    ("is_sensor", 0x005BF010, 0x005BF12D),
    ("base_find", 0x004E3B80, 0x004E3C5F),
    ("whose_territory", 0x004E3EF0, 0x004E3F9D),
    ("label lookup", 0x006169A0, 0x006169BB),
    ("string copy entry", 0x00645460, 0x00645467),
    ("string copy body", 0x006454D1, 0x00645550),
)
FUNCTIONS = (BATTLE, *DEPENDENCIES)
LABEL_TABLE = 0x009F1000
LABEL_POOL = 0x009F3000
LABELS = {91: "rocky", 435: "land_guns", 576: "altitude", 525: "open_ground",
          358: "bunker", 613: "sensor"}
STRENGTHS = 0x009F4000
BATTLE_STATE = 0x00915614
DISPLAY_TEXT = 0x0090F554
DISPLAY_PERCENT = 0x009155F0
TERRAIN_LABEL = 0x0090F550
SENSOR_POSITIONS = {"target": (2, 0), "near": (3, 1), "distant": (7, 7)}
# Storage permitted to change, including the two caller-supplied output words.
OUTPUTS = ((STRENGTHS, 8), (basic.COMBAT_MORALE, 8), (BATTLE_STATE, 16),
           (DISPLAY_TEXT, 640), (DISPLAY_PERCENT, 32), (TERRAIN_LABEL, 4))


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported artillery contract")
    values = case["input"]
    _fields(values, {"mode", "attacker", "defender", "bunker", "sensor",
                     "altitude_percent", "land_guns_percent", "sensor_percent"})
    if values["mode"] not in ("duel", "bombardment"):
        raise ProtocolError("expected duel or bombardment")
    for role in ("attacker", "defender"):
        unit = values[role]
        _fields(unit, {"triad", "altitude", "weapon", "armor", "morale"})
        if unit["triad"] not in ("land", "sea"):
            raise ProtocolError("expected land or sea")
        low, high = (3, 7) if unit["triad"] == "land" else (0, 2)
        _integer(unit["altitude"], low, high, "altitude")
        _integer(unit["weapon"], 1, 24, "weapon")
        _integer(unit["armor"], 1, 12, "armor")
        _integer(unit["morale"], 0, 6, "morale")
    if type(values["bunker"]) is not bool or values["sensor"] not in ("none", *SENSOR_POSITIONS):
        raise ProtocolError("invalid bunker or sensor fixture")
    if values["mode"] == "bombardment" and values["defender"]["triad"] != "land":
        raise ProtocolError("the bombardment target must be conventional non-artillery land")
    if values["mode"] == "duel" and (values["bunker"] or values["sensor"] != "none"):
        raise ProtocolError("duels require clear tiles without improvements")
    for field in ("altitude_percent", "land_guns_percent", "sensor_percent"):
        _integer(values[field], 0, 100, field)
    return values


def word(value):
    return struct.pack("<i", value)


def fixture(image, values):
    units = []
    for owner, role in enumerate(("attacker", "defender"), start=1):
        unit = values[role]
        units.append(dict(owner=owner, weapon_offense=unit["weapon"], armor_defense=unit["armor"],
                          unit_morale=unit["morale"], social_morale=0, faction_morale=0,
                          damage=0, abilities=[]))
    controls = dict(basic.fixture(units))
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
        controls[0x0094A379 + chassis * 144] = bytes((sea, 0, 0, 0, 0))
        prototype_slot = basic.PROTOTYPES + (index + 2) * basic.RECORD_SIZE
        prototype = bytearray(controls[prototype_slot])
        prototype[36] = chassis
        if not sea and (index == 0 or values["mode"] == "duel"):
            struct.pack_into("<I", prototype, 32, 0x8000)  # Heavy Artillery
        controls[prototype_slot] = bytes(prototype)
        controls[0x00946F5C + (index + 1) * basic.FACTION_RULE_STRIDE] = word(0)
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

    controls[0x009A64CC] = word(0)   # zero bases
    controls[0x009A6554] = word(-1)  # no Pholus Mutagen
    # Neutralize unrelated combat rules. Each declared percentage is a separate
    # rules-field fixture. Chassis, weapon and armor tables only cover these units.
    for address in range(0x009497B8, 0x00949824, 4):
        controls[address] = word(0)
    controls[0x009497EC] = word(values["land_guns_percent"])
    controls[0x009497F0] = word(values["altitude_percent"])
    controls[0x00949820] = word(values["sensor_percent"])
    for start in (0x0066EFBC, 0x0066F440):
        offset = start - IMAGE_BASE
        controls[start] = image[offset:offset + 25 * 4]  # original neighborhood offsets

    pool = bytearray(4)
    for slot, token in LABELS.items():
        controls[LABEL_TABLE + slot*4] = word(LABEL_POOL + len(pool))
        pool.extend(token.encode("ascii") + b"\0")
        pool.extend(bytes(-len(pool) % 4))
    controls[0x009B90F8] = word(LABEL_TABLE)
    controls[0x009B90DC] = word(LABEL_POOL)
    controls[0x009B90E4] = word(len(pool))
    controls[LABEL_POOL] = bytes(pool)
    for address, size in OUTPUTS:
        controls[address] = b"\xff" * size
    return tuple(controls.items())


def observe(oracle, values):
    ranges = tuple((start, start + size) for start, size in OUTPUTS)
    mode = 3 if values["mode"] == "duel" else 1
    _, outputs = oracle.execute(
        ALGORITHM, (0, 1, STRENGTHS, STRENGTHS + 4, mode), fixture(oracle.image, values),
        function=BATTLE, dependencies=tuple(fn[1:] for fn in DEPENDENCIES),
        mutable=ranges, readback=ranges, allow_argument_writes=True, instruction_limit=5000,
    )
    strengths, morale, state, labels, percentages, terrain = outputs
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
            "morale": list(struct.unpack("<ii", morale)),
            "battle_state": list(counts_and_state[2:]), "modifiers": modifiers,
            "terrain_label": None if terrain_pointer == -1 else LABELS[91]}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
