"""Observe Classic base ecology, unit support and citizen mood in guarded fixtures."""

import struct

from classic_smac.runtime import IMAGE_BASE, run
from classic_smac.tiles import BASE_STRIDE, BASE_TABLE, FACTION_STRIDE, MAP_POINTER, HALF_WIDTH, TILE_SIZE
from economy.blocks import Blocks
from economy import economy_ecology_original as ecology
from economy import economy_garrison_original as garrison
from original import STACK_BASE, ProbeError
from protocol import ProtocolError

TILES = 0x9F0000
CURRENT_BASE = 0x918720
BASE_ID = 0x6AAE18
HUMAN_MASK = 0x959FF0
RADIUS = ("base_yield, final radius scan", 0x4FE915, 0x4FEB17)
MINERALS = ("base_minerals", 0x4FF1E0, 0x4FF6A9)
SUPPORT = ("base_support", 0x4FEB20, 0x4FF07D)
PSYCH = ("base_psych", 0x4FFA00, 0x5007A6)
FACILITIES = (("has_fac_built", 0x421D20, 0x421D96), ("facility bitfield", 0x51FC50, 0x51FC76))
FUNCTIONS = {
    ecology.ALGORITHM: (RADIUS, MINERALS, *FACILITIES, ("bit count", 0x51FC80, 0x51FC9E)),
    garrison.ALGORITHM: (SUPPORT, PSYCH, *FACILITIES, ("has_abil", 0x5D6310, 0x5D6330),
                        ("veh_at", 0x5D7FE0, 0x5D80EA), ("stack_fix, single player", 0x5D04D0, 0x5D04ED)),
}
MINERAL_FIELDS = {"mineral_intake": 192, "mineral_consumption": 240, "mineral_inefficiency": 224,
                  "mineral_surplus": 208, "final_mineral_surplus": 148, "eco_damage": 72}
COUNTERS = {"support_eligible_units": 0x9186A8, "charged_units": 0x9186A4,
            "upkeep_minerals": 0x91867C, "pacifism_units": 0x9186A0}
ROWS = {"talents": 0x918660, "drones": 0x91864C, "superdrones": 0x918638}
VEHICLES = 0x9951B0
PROTOTYPES = 0x9B01E8
SP = STACK_BASE + 0x800


def validate(algorithm, data):
    if algorithm == ecology.ALGORITHM:
        ecology.validate_input(data)
    elif algorithm == garrison.ALGORITHM:
        garrison.validate_input(data)
        if "brood_pit" in data["facilities"]:
            raise ProtocolError("Brood Pit requires Alien Crossfire")
    else:
        raise ProtocolError("unknown Classic base algorithm")


def base_record(x, y, population, buildings, numbers):
    base = bytearray(BASE_STRIDE)
    struct.pack_into("<hhBBB", base, 0, x, y, 1, 1, population)
    for name in buildings:
        bit = numbers[name]
        base[140 + bit // 8] |= 1 << (bit % 8)
    return base


def machine(oracle, algorithm, fixture, scalars, mutable, stop):
    stack = bytearray(0x1000)
    struct.pack_into("<I", stack, SP - STACK_BASE, stop)
    scalar_data = [(address, struct.pack("<i", value)) for address, value in scalars.items()]
    return Blocks(oracle.image, [f[1:] for f in FUNCTIONS[algorithm]],
                  [(STACK_BASE, stack), *fixture, *scalar_data],
                  [(STACK_BASE, STACK_BASE + len(stack)), *mutable])


def call(cpu, function, stop):
    cpu.run(function[1], stop, {"esp": SP})
    if cpu.reg("esp") != SP + 4:
        raise ProbeError(f"{function[0]} did not return on its cdecl stack")


def observe_ecology(oracle, data):
    base = base_record(8, 8, 8, data["facilities"], ecology.FACILITIES)
    struct.pack_into("<i", base, MINERAL_FIELDS["mineral_intake"], data["minerals"])
    offsets = [(addr, oracle.image[addr - IMAGE_BASE:addr - IMAGE_BASE + 84])
               for addr in (0x690D14, 0x691198)]
    dx, dy = [struct.unpack("<21i", values) for _, values in offsets]
    tiles = bytearray(16 * 8 * TILE_SIZE)
    worked = 0
    for tile in data["tiles"]:
        slot = tile["slot"]
        x, y = 8 + dx[slot], 8 + dy[slot]
        if tile["worked"]:
            worked |= 1 << slot
        items = sum(ecology.ITEMS[name] for name in tile["items"])
        struct.pack_into("<I", tiles, (y * 8 + x // 2) * TILE_SIZE + 8, items)
    struct.pack_into("<I", base, 120, worked)
    f = FACTION_STRIDE  # human owner 1
    scalars = {
        CURRENT_BASE: BASE_TABLE, BASE_ID: 0, HUMAN_MASK: 2, MAP_POINTER: TILES,
        0x9B8AF8: 16, 0x9B8AFC: 16, HALF_WIDTH: 8, 0x9B8B14: 1,
        0x918684: data["convoy_in"], 0x918694: data["convoy_out"], 0x91867C: data["unit_upkeep"],
        0x95D608 + f: data["clean_mineral_modifier"], 0x95D9B0 + f: 0,
        0x95D410 + f: data["planet"], 0x95D1B0 + f: data["difficulty"],
        0x95D504 + f: data["tech_ranking"], 0x95D510 + f: data["transcendent_techs"],
        0x9B9540: data["native_life"], 0x9B8B04: 0, 0x9BA3D8: 1,
        0x95D380 + f: 0, 0x959FC8: 0,
        **dict.fromkeys((0x95A08C, 0x95A090, 0x95A05C, 0x95A098, 0x95A088), -1),
    }
    mutable = [(BASE_TABLE + offset, BASE_TABLE + offset + 4) for offset in MINERAL_FIELDS.values()]
    cpu = machine(oracle, ecology.ALGORITHM, [(BASE_TABLE, base), (TILES, tiles), *offsets],
                  scalars, mutable, RADIUS[2])
    cpu.run(RADIUS[1], RADIUS[2], {"esp": SP - 0x100})
    weighted = cpu.i32(BASE_TABLE + 72)
    call(cpu, MINERALS, RADIUS[2])
    return {"terraform_weight": weighted, **{k: cpu.i32(BASE_TABLE + v) for k, v in MINERAL_FIELDS.items()}}


def observe_garrison(oracle, data):
    base = base_record(0, 0, data["population"], data["facilities"], garrison.FACILITIES)
    struct.pack_into("<i", base, 256, data["psych"])
    prototypes = bytearray(52 * len(garrison.KINDS))
    for i, name in enumerate(garrison.KINDS):
        pos = i * 52
        prototypes[pos + 36] = int(name == "aircraft")
        prototypes[pos + 42] = 0 if name == "aircraft" else 2
        abilities = {"clean_infantry": 0x10000, "police_infantry": 0x400000}
        struct.pack_into("<I", prototypes, pos + 32, abilities.get(name, 0))
    n = len(data["units"])
    vehicles = bytearray(52 * n)
    for i, name in enumerate(data["units"]):
        pos = i * 52
        struct.pack_into("<h", vehicles, pos + 10, garrison.KINDS.index(name))
        vehicles[pos + 14] = 1
        struct.pack_into("<hhh", vehicles, pos + 46, 0, i + 1 if i + 1 < n else -1, i - 1)
    tiles = bytearray(TILE_SIZE * 8)
    tiles[0], tiles[2], tiles[8] = 0x60, 1, 3 if n else 1
    fixture = [(BASE_TABLE, base), (TILES, tiles), (PROTOTYPES, prototypes)]
    if n:
        fixture.append((VEHICLES, vehicles))
    f = FACTION_STRIDE
    scalars = {
        CURRENT_BASE: BASE_TABLE, BASE_ID: 0, HUMAN_MASK: 2, 0x959FD0: n, 0x918724: 0,
        0x949308: 0, MAP_POINTER: TILES, 0x9B8AF8: 4, 0x9B8AFC: 4, HALF_WIDTH: 2,
        0x9B7141: 0, 0x9B7141 + 144: 2, 0x9B6FB0: 1, 0x9B8B10: 56,
        0x95D3FC + f: data["support"], 0x95D400 + f: data["talent"], 0x95D408 + f: data["police"],
        0x95D1B0 + f: data["difficulty"], 0x95D3F8 + f: 0, 0x95E200 + f: data["faction_base_count"],
        0x95D3D4 + f: 0, 0x95A9A8 + 1436: 0, 0x95A9AC + 1436: 0,
        **dict.fromkeys((0x95A034, 0x95A038, 0x95A01C, 0x95A084, 0x95A080, 0x95A054), -1),
    }
    arrays = {0x918680: 16, 0x918690: 16, 0x95D99C + f: 4,
              **dict.fromkeys(ROWS.values(), 20), **dict.fromkeys(COUNTERS.values(), 4)}
    fixture.extend((addr, bytes(size)) for addr, size in arrays.items())
    mutable = [(addr, addr + size) for addr, size in arrays.items()]
    mutable.append((BASE_TABLE + 276, BASE_TABLE + 288))
    mutable.extend((VEHICLES + 52*i + 4, VEHICLES + 52*i + 8) for i in range(n))
    cpu = machine(oracle, garrison.ALGORITHM, fixture, scalars, mutable, PSYCH[2])
    for function in (SUPPORT, PSYCH):
        call(cpu, function, PSYCH[2])
    return {
        **{name: cpu.i32(addr) for name, addr in COUNTERS.items()},
        "vehicle_state_flags": [cpu.i32(VEHICLES + 52*i + 4) for i in range(n)],
        "psych_rows": [{name: cpu.i32(addr + 4*i) for name, addr in ROWS.items()} for i in range(5)],
        "final": {key: cpu.i32(BASE_TABLE + 276 + 4*i) for i, key in enumerate(ROWS)},
    }


def observe(oracle, algorithm, data):
    return (observe_ecology if algorithm == ecology.ALGORITHM else observe_garrison)(oracle, data)


if __name__ == "__main__":
    raise SystemExit(run(observe, FUNCTIONS, validate))
