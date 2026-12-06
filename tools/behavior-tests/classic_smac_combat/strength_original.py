"""Observe Classic tactical battle_compute on two controlled combatants."""
import struct

from classic_smac import combat as basic
from classic_smac.core import word
from classic_smac.runtime import IMAGE_BASE, run
from classic_smac_deep import artillery as art
from combat_tactical import strength_original as contract
from original import ProbeError
from protocol import ProtocolError

ALGORITHM = contract.ALGORITHM
FUNCTIONS = (art.BATTLE, *art.DEPENDENCIES, basic.FACILITY_BIT, basic.PSI_FACTOR,
             ("morale_alien", 0x515D50, 0x515E0A), ("speed_proto", 0x5D9400, 0x5D9527),
             ("abil_index", 0x597D70, 0x597D84))
CHASSIS, MODES, FACILITIES, SURFACES = contract.CHASSIS, contract.MODES, contract.FACILITIES, contract.SURFACES
ABILITIES = {k: v for k, v in contract.ABILITIES.items() if k not in ("soporific_gas", "dissociative_wave")}
WEAPONS = {"conventional": (1, 4), "psi": (basic.PSI_WEAPON_ID, -1)}
ARMOR = {"conventional": (1, 2), "psi": (basic.PSI_ARMOR_ID, -1)}
LABELS = {slot: name for slot, name in contract.LABELS.items()
          if name not in ("resonance_attack", "resonance_defense", "pulse_defense")}
EXTRA_NAMES = {0x9B6C68 + 11*28: "empath", 0x96E970: "naval_yard", 0x96E9A0: "aerospace_complex"}
PROJECTS = {"defense_force": 0x95A030, **{k: basic.PROJECT_SLOTS[k] for k in
            ("dream_twister", "neural_amplifier", "pholus_mutagen")}}
BASE_TABLE = basic.BASE_OWNER - 4
SCRATCH = ((0x9C0B88, 80),)
RULES = {0x9BA428: 3, 0x9BA4A8: 25, 0x9BA4D4: 50, 0x9BA4D8: 25,
         0x9BA4DC: 50, 0x9BA4E0: 25, 0x9BA4E4: 25, 0x9BA4EC: 50,
         0x9BA4F0: 50, 0x9BA4F4: 25, 0x9BA4F8: 50, 0x9BA4FC: 100,
         0x9BA500: 50, 0x9BA504: 50, 0x9BA508: 100, 0x9BA50C: 100,
         0x9BA510: 25, 0x9BA514: 10}


def shared(values):
    return all(unit["weapon"] in WEAPONS and unit["armor"] in ARMOR
               and all(name in ABILITIES for name in unit["abilities"])
               for unit in (values["attacker"], values["defender"]))


def validate(algorithm, values):
    contract.validate_case({"algorithm": algorithm, "input": values})
    if not shared(values):
        raise ProtocolError("expansion-only tactical strength component")


def labels_fixture():
    pool = bytearray(4)
    controls = {}
    pointers = {}
    for address, name in [(art.LABEL_TABLE + i*4, t) for i, t in LABELS.items()] + list(EXTRA_NAMES.items()):
        pointer = art.LABEL_POOL + len(pool)
        controls[address] = word(pointer)
        pointers[pointer] = name
        pool.extend(name.encode("ascii") + b"\0")
        pool.extend(bytes(-len(pool) % 4))
    controls.update({0x9C15B8: word(art.LABEL_TABLE), 0x9C159C: word(art.LABEL_POOL),
                     0x9C15A4: word(len(pool)), art.LABEL_POOL: bytes(pool)})
    return controls, pointers


LABEL_FIXTURE, LABEL_POINTERS = labels_fixture()


def fixture(image, v):
    controls = dict(LABEL_FIXTURE)
    controls.update({basic.MAP_DIMENSIONS: struct.pack("<ii", 8, 8), basic.MAP_HALF_WIDTH: word(4),
                     art.MAP_FLAGS: word(1), basic.MAP_POINTER: word(basic.MAP_FIXTURE),
                     0x959FD4: word(int(bool(v["base_population"])) + int(v["project"] != "none")), 0x959FD0: word(2),
                     0x959FDC: word(v["turn"]), 0x959FCC: word(v["difficulty"]),
                     0x959FF0: word(2),
                     0x9BA48C: struct.pack("<6i", 3, 1, 1, 2, 1, 1),
                     0x95A088: word(-1), 0x95A044: word(-1)})
    for name, addr in PROJECTS.items():
        controls[addr] = word(1 if v["project"] == name else -1)
    host_owner = 1 if v["project"] == "dream_twister" else 2
    for address, n in RULES.items():
        controls[address] = word(n)
    for address in (0x9BA4AC, 0x9BA4E8):
        controls[address] = word(0)
    for address in (0x9BA4B0, 0x9BA4B4):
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
        controls[basic.CHASSIS_TRIAD - 1 + 144 * chassis] = bytes((speed, triad, 0, 0, 0, 0))
        controls[basic.WEAPON_OFFENSE + weapon*16] = struct.pack("<bBB", offense, 0, 0)
        controls[basic.ARMOR_DEFENSE + armor*16] = struct.pack("<b", defense)
        for addr, value in ((basic.SOCIAL_MORALE, u["social_morale"]), (basic.PENDING_SOCIAL_MORALE, u["social_morale"]),
                            (0x95D43C, u["planet"]), (0x95D380, 0),
                            (0x95D1B0, v["difficulty"] if owner == 1 else 3)):
            controls[addr + owner*basic.FACTION_STRIDE] = word(value)
        for addr, value in ((basic.FACTION_RULE_MORALE, 0), (basic.FACTION_PSI, u["faction_psi"]),
                            (basic.FACTION_RULE_FLAGS, 0x400 if index == 0 and v["fanatic"] else 0)):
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
        remote = bytearray(basic.BASE_STRIDE)
        struct.pack_into("<hh", remote, 0, 7, 7)
        remote[4], remote[6] = host_owner, 4
        controls[BASE_TABLE + basic.BASE_STRIDE] = bytes(remote)
        tiles[31*44 + 2] = host_owner
        tiles[31*44 + 7] = host_owner
        struct.pack_into("<I", tiles, 31*44 + 8, 1)
    controls[basic.MAP_FIXTURE] = bytes(tiles)
    base = bytearray(basic.BASE_STRIDE)
    struct.pack_into("<hh", base, 0, 2, 0)
    base[4], base[6] = 2, v["base_population"]
    for facility in v["facilities"]:
        i = FACILITIES[facility]
        base[(basic.BASE_FACILITIES - BASE_TABLE) + i//8] |= 1 << (i % 8)
    controls[BASE_TABLE] = bytes(base)
    # The original routines consume these static direction tables and punctuation.
    for address, size in ((0x690D14, 100), (0x691198, 100), (0x6A6734, 4),
                          (0x6A68E0, 8)):
        offset = address - IMAGE_BASE
        controls[address] = image[offset:offset+size]
    for address, size in (*art.OUTPUTS, *SCRATCH):
        controls[address] = b"\xff" * size
    return tuple(controls.items())


def observe(oracle, v):
    ranges = tuple((address, address + size) for address, size in art.OUTPUTS)
    mutable = ranges + tuple((address, address + size) for address, size in SCRATCH)
    _, (strength, state, labels, percents, terrain) = oracle.execute(
        ALGORITHM, (0, 1, art.STRENGTHS, art.STRENGTHS + 4, MODES[v["mode"]]),
        fixture(oracle.image, v), function=art.BATTLE, dependencies=tuple(fn[1:] for fn in FUNCTIONS[1:]),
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
    return {"strengths": list(struct.unpack("<ii", strength)), "morale": list(counts[2:]),
            "modifiers": modifiers,
            "terrain_label": LABEL_POINTERS.get(terrain_pointer)}


if __name__ == "__main__":
    raise SystemExit(run(lambda oracle, algorithm, values: observe(oracle, values),
                         {ALGORITHM: FUNCTIONS}, validate))
