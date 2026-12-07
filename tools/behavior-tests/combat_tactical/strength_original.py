"""Run tactical battle_compute with two fully specified synthetic combatants."""

import struct

import combat_original as basic
from combat import combat_artillery_original as art
from combat import combat_morale_original as training
from combat.trace_runner import run_adapter
from original import FACTION_STRIDE, IMAGE_BASE, MAP_FLAGS, ProbeError, _integer
from protocol import ProtocolError, _fields

ALGORITHM = "combat.tactical_strength.v1"
BATTLE = art.BATTLE
FUNCTIONS = (*art.FUNCTIONS, training.FACILITY_BIT,
             ("morale_alien", 0x00501350, 0x005014F1),
             ("speed_proto", 0x005C13B0, 0x005C1532),
             ("abil_index", 0x00581170, 0x00581187),
             ("abs", 0x00644F3A, 0x00644F45),
             ("string concatenate", 0x00645470, 0x006454D1))
OUTPUTS = art.OUTPUTS
SCRATCH = ((0x009B86A0, 80), (0x0090EA04, 4))
CHASSIS = {"infantry": (0, 1, 0), "rover": (1, 2, 0), "foil": (3, 4, 1), "jet": (5, 8, 2)}
ABILITIES = {"amphibious": 0x8, "sam": 0x20, "aaa": 0x100, "jammer": 0x200,
             "empath": 0x800, "blink": 0x20000, "trance": 0x40000, "nerve_gas": 0x100000,
             **basic.ABILITIES}
FACILITIES = {"hq": 1, "creche": 2, "perimeter": 4, "tachyon": 5, "naval": 28, "aerospace": 29}
WEAPONS = {"conventional": (1, 4), "psi": (15, -1), "resonance_laser": (12, 6),
           "resonance_bolt": (13, 12)}
ARMOR = {"conventional": (1, 2), "psi": (9, -1), "resonance_3": (11, 3), "resonance_8": (13, 8)}
MODES = {"direct": 0, "air_defense": 8, "intercept": 16, "air_defense_intercept": 24}
SURFACES = {"clear": 0, "rocky": 0, "fungus": 0x20, "forest": 0x200000}
LABELS = {**art.LABELS, 291: "forest", 329: "trance", 330: "downhill", 331: "terrain",
          332: "base", 335: "in_port", 336: "jammer", 337: "tracking", 338: "fungus",
          341: "nerve_gas", 342: "faction_psi", 343: "dream_twister", 344: "neural_amp",
          354: "perimeter", 357: "tachyon", 428: "base_vs_blink", 439: "non_combat",
          441: "uphill", 448: "ground_strike", 449: "air_to_air", 528: "fanatic",
          547: "infantry_vs_base", 548: "rough_vs_mobile", 606: "road_attack",
          611: "mobile_in_open", 612: "mobile_vs_base", 625: "planet",
          1110: "resonance_attack", 1111: "resonance_defense", 1112: "pulse_defense"}
EXTRA_NAMES = {0x009AB538 + 11 * 28: "empath", 0x009A50A8: "naval_yard",
               0x009A50D8: "aerospace_complex"}
PROJECTS = {"defense_force": 0x009A6528, "dream_twister": 0x009A6560,
            "neural_amplifier": 0x009A6538, "pholus_mutagen": 0x009A6554}

UNIT_BOUNDS = {"morale": (0, 6), "reactor": (1, 4), "planet": (-4, 4),
               "social_morale": (-4, 4), "faction_psi": (-50, 50), "altitude": (0, 7)}
UNIT_OPTIONS = {"chassis": CHASSIS, "weapon": WEAPONS, "armor": ARMOR}
RULES = {0x00949738: 3, 0x009497B8: 25, 0x009497E4: 50, 0x009497E8: 25,
         0x009497EC: 50, 0x009497F0: 25, 0x009497F4: 25, 0x009497FC: 50,
         0x00949800: 50, 0x00949804: 25, 0x00949808: 50, 0x0094980C: 100,
         0x00949810: 50, 0x00949814: 50, 0x00949818: 100, 0x0094981C: 100,
         0x00949820: 25, 0x00949824: 10}


def options(values, options_by_field):
    for field, choices in options_by_field.items():
        if not isinstance(values[field], str) or values[field] not in choices:
            raise ProtocolError(f"unsupported {field}")


def names(items, allowed):
    if (not isinstance(items, list) or any(not isinstance(i, str) or i not in allowed for i in items)
            or len(set(items)) != len(items)):
        raise ProtocolError("expected unique supported names")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported tactical strength contract")
    v = case["input"]
    _fields(v, {"attacker", "defender", "mode", "terrain", "bunker", "sensor", "base_population",
                "facilities", "project", "fanatic", "elevation_rule", "turn", "difficulty", "wild"})
    for side in ("attacker", "defender"):
        u = v[side]
        _fields(u, {*UNIT_OPTIONS, *UNIT_BOUNDS, "abilities"})
        options(u, UNIT_OPTIONS)
        names(u["abilities"], ABILITIES)
        for key, bounds in UNIT_BOUNDS.items():
            _integer(u[key], *bounds, key)
    options(v, {"mode": MODES, "terrain": SURFACES, "project": ("none", *PROJECTS),
                "wild": ("none", "attacker", "defender")})
    names(v["facilities"], FACILITIES)
    for field in ("bunker", "sensor", "fanatic"):
        if type(v[field]) is not bool:
            raise ProtocolError(f"{field} must be a boolean")
    for key, bounds in {"base_population": (0, 127), "difficulty": (0, 5), "turn": (0, 500),
                        "elevation_rule": (0, 50)}.items():
        _integer(v[key], *bounds, key)
    if (v["facilities"] or v["project"] != "none") and not v["base_population"]:
        raise ProtocolError("facilities and project cases require a base")
    if v["wild"] != "none":
        if v["base_population"] and v["wild"] == "defender":
            raise ProtocolError("wild defender cannot occupy a faction base")
        u = v[v["wild"]]
        if (u["chassis"], u["weapon"], u["armor"]) != ("infantry", "psi", "psi"):
            raise ProtocolError("wild fixture requires a mind worm")
    return v


def labels_fixture():
    pool = bytearray(4)
    controls = {}
    pointers = {}
    for address, name in [(art.LABEL_TABLE + i*4, t) for i, t in LABELS.items()] + list(EXTRA_NAMES.items()):
        pointer = art.LABEL_POOL + len(pool)
        controls[address] = art.word(pointer)
        pointers[pointer] = name
        pool.extend(name.encode("ascii") + b"\0")
        pool.extend(bytes(-len(pool) % 4))
    controls.update({0x009B90F8: art.word(art.LABEL_TABLE), 0x009B90DC: art.word(art.LABEL_POOL),
                     0x009B90E4: art.word(len(pool)), art.LABEL_POOL: bytes(pool)})
    return controls, pointers


LABEL_FIXTURE, LABEL_POINTERS = labels_fixture()


def fixture(image, v):
    word = art.word
    controls = dict(LABEL_FIXTURE)
    controls.update({basic.MAP_DIMENSIONS: struct.pack("<ii", 8, 8), basic.MAP_HALF_WIDTH: word(4),
                     MAP_FLAGS: word(1), basic.MAP_POINTER: word(basic.MAP_FIXTURE),
                     0x009A64CC: word(int(bool(v["base_population"])) + int(v["project"] != "none")), 0x009A64C8: word(2),
                     0x009A64D4: word(v["turn"]), 0x009A64C4: word(v["difficulty"]),
                     0x009A64E8: word(2), 0x009A6488: word(1),
                     0x0094979C: struct.pack("<6i", 3, 1, 1, 2, 1, 1),
                     0x009A65A0: word(-1), 0x009A653C: word(-1)})
    for name, addr in PROJECTS.items():
        controls[addr] = word(1 if v["project"] == name else -1)
    host_owner = 1 if v["project"] == "dream_twister" else 2
    for address, n in RULES.items():
        controls[address] = word(n)
    for address in (0x009497BC, 0x009497F8):
        controls[address] = word(0)
    for address in (0x009497C0, 0x009497C4):
        controls[address] = word(v["elevation_rule"])
    tiles = bytearray(bytes((96, 64, 15, 1, 255, 0, 0, 255)) + bytes(36)) * 32
    for index, role in enumerate(("attacker", "defender")):
        u = v[role]
        owner = 0 if v["wild"] == role else index + 1
        proto_id = 8 if owner == 0 else (index + 1)*64 + 2
        chassis, speed, triad = CHASSIS[u["chassis"]]
        weapon, offense = WEAPONS[u["weapon"]]
        armor, defense = ARMOR[u["armor"]]
        vehicle = bytearray(basic.RECORD_SIZE)
        struct.pack_into("<hh", vehicle, 0, 2 * index, 0)
        struct.pack_into("<h", vehicle, 10, proto_id)
        vehicle[14], vehicle[36] = owner, u["morale"]
        struct.pack_into("<hhh", vehicle, 46, -1, -1, -1)
        controls[basic.VEHICLES + index*basic.RECORD_SIZE] = bytes(vehicle)
        proto = bytearray(basic.RECORD_SIZE)
        struct.pack_into("<I", proto, 32, sum(ABILITIES[a] for a in u["abilities"]))
        proto[36:40] = bytes((chassis, weapon, armor, u["reactor"]))
        proto[42] = 1
        controls[basic.PROTOTYPES + proto_id*basic.RECORD_SIZE] = bytes(proto)
        controls[0x0094A378 + 144*chassis] = bytes((speed, triad, 0, 0, 0, 0))
        controls[basic.WEAPON_OFFENSE + weapon*16] = struct.pack("<bBB", offense, 0, 0)
        controls[basic.ARMOR_DEFENSE + armor*16] = struct.pack("<b", defense)
        for addr, value in ((basic.SOCIAL_MORALE, u["social_morale"]), (0x0096CC3C, u["social_morale"]),
                            (0x0096CC74, u["planet"]), (0x0096CBB8, 0),
                            (0x0096C9E8, v["difficulty"] if owner == 1 else 3)):
            controls[addr + owner*FACTION_STRIDE] = word(value)
        controls[0x00946138 + owner*4] = word(0)
        for addr, value in ((basic.FACTION_RULE_MORALE, 0), (0x00946F4C, u["faction_psi"]),
                            (basic.FACTION_RULE_FLAGS, 0x400 if index == 0 and v["fanatic"] else 0),
                            (0x00946F5C, 0)):
            controls[addr + owner*basic.FACTION_RULE_STRIDE] = word(value)
        tile = index*44
        tiles[tile] = u["altitude"] << 5
        tiles[tile + 2] = owner
        tiles[tile + 7] = owner
        items = 2
        if index:
            items |= SURFACES[v["terrain"]] | int(bool(v["base_population"]))
            items |= (0x800 if v["bunker"] else 0) | (0x80000000 if v["sensor"] else 0)
            tiles[tile + 5] = 0x80 if v["terrain"] == "rocky" else 0
        struct.pack_into("<I", tiles, tile + 8, items)
    if v["project"] != "none":
        remote = bytearray(training.BASE_STRIDE)
        struct.pack_into("<hh", remote, 0, 7, 7)
        remote[4], remote[6] = host_owner, 4
        controls[training.BASE_TABLE + training.BASE_STRIDE] = bytes(remote)
        tiles[31*44 + 2] = host_owner
        tiles[31*44 + 7] = host_owner
        struct.pack_into("<I", tiles, 31*44 + 8, 1)
    controls[basic.MAP_FIXTURE] = bytes(tiles)
    base = bytearray(training.BASE_STRIDE)
    struct.pack_into("<hh", base, 0, 2, 0)
    base[4], base[6] = 2, v["base_population"]
    for facility in v["facilities"]:
        i = FACILITIES[facility]
        base[training.FACILITY_OFFSET + i//8] |= 1 << (i % 8)
    controls[training.BASE_TABLE] = bytes(base)
    # The original routines consume these static direction tables and punctuation.
    for address, size in ((0x0066EFBC, 100), (0x0066F440, 100), (0x00682820, 4),
                          (0x00682E98, 8)):
        offset = address - IMAGE_BASE
        controls[address] = image[offset:offset+size]
    for address, size in (*OUTPUTS, *SCRATCH):
        controls[address] = b"\xff" * size
    return tuple(controls.items())


def observe(oracle, v):
    ranges = tuple((address, address + size) for address, size in OUTPUTS)
    mutable = ranges + tuple((address, address + size) for address, size in SCRATCH)
    _, (strength, morale, state, labels, percents, terrain) = oracle.execute(
        ALGORITHM, (0, 1, art.STRENGTHS, art.STRENGTHS + 4, MODES[v["mode"]]),
        fixture(oracle.image, v), function=BATTLE, dependencies=tuple(fn[1:] for fn in FUNCTIONS[1:]),
        mutable=mutable, readback=ranges, allow_argument_writes=True, instruction_limit=25000,
        timeout_microseconds=1_000_000)
    counts = struct.unpack("<4i", state)
    modifiers = {}
    for index, side in enumerate(("attacker", "defender")):
        if not 0 <= counts[index] <= 4:
            raise ProbeError("invalid native modifier count")
        entries = []
        for slot in range(index*4, index*4 + counts[index]):
            raw = labels[80*slot:80*(slot+1)]
            if b"\0" not in raw:
                raise ProbeError("unterminated native modifier label")
            entries.append({"label": raw.partition(b"\0")[0].decode("ascii"),
                            "percent": struct.unpack_from("<i", percents, 4*slot)[0]})
        modifiers[side] = entries
    terrain_pointer, = struct.unpack("<i", terrain)
    if terrain_pointer != -1 and terrain_pointer not in LABEL_POINTERS:
        raise ProbeError("unknown terrain pointer")
    return {"strengths": list(struct.unpack("<ii", strength)), "morale": list(struct.unpack("<ii", morale)),
            "battle_state": list(counts[2:]), "modifiers": modifiers,
            "terrain_label": LABEL_POINTERS.get(terrain_pointer)}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
