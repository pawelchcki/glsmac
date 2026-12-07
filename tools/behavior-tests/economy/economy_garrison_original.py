#!/usr/bin/env python3
"""Trace unit support and the five psych rows in a single synthetic garrison."""

from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from economy.blocks import Blocks
from economy.reference_runner import run_contract
from original import STACK_BASE, ProbeError, _fields, _integer
from protocol import ProtocolError

ALGORITHM = "economy.garrison_support_psych.v1"
SUPPORT = ("base_support", 0x4E9550, 0x4E9B4A)
PSYCH = ("base_psych", 0x4EA540, 0x4EB481)
FUNCTIONS = (SUPPORT, PSYCH, ("has_fac_built", 0x421670, 0x4216E9),
             ("facility bitfield", 0x50BA00, 0x50BA27), ("has_abil", 0x5BF1F0, 0x5BF310),
             ("veh_at", 0x5BFE90, 0x5BFF9E), ("stack_fix, single-player path", 0x5B8E10, 0x5B8E36))
BASE = 0x97D040
VEHICLES = 0x952828
PROTOTYPES = 0x9AB868
FACTION = 0x20CC
TILES = 0x9F0000
KINDS = ("infantry", "police_infantry", "clean_infantry", "aircraft")
FACILITIES = {"recreation_commons": 6, "hologram_theatre": 11, "paradise_garden": 12,
              "research_hospital": 17, "punishment_sphere": 23, "brood_pit": 35}
LIMITS = {"population": (1, 16), "support": (-6, 6), "police": (-6, 6),
          "talent": (-4, 4), "difficulty": (0, 5), "psych": (0, 80), "faction_base_count": (1, 96)}
COUNTERS = {"support_eligible_units": 0x90E8FC, "charged_units": 0x90EA08,
            "upkeep_minerals": 0x90E91C, "pacifism_units": 0x90E980}
ROWS = {"talents": 0x90E984, "drones": 0x90E920, "superdrones": 0x90E94C}


def validate_input(data):
    _fields(data, {*LIMITS, "units", "facilities"})
    for key, (low, high) in LIMITS.items():
        _integer(data[key], low, high, key)
    units, facilities = data["units"], data["facilities"]
    if type(units) is not list or len(units) > 16 or any(v not in KINDS for v in units):
        raise ProtocolError("expected up to 16 supported garrison unit names")
    if (type(facilities) is not list or
            any(type(v) is not str or v not in FACILITIES for v in facilities)
            or len(set(facilities)) != len(facilities)):
        raise ProtocolError("expected distinct supported facility names")


def probe(oracle, data):
    base = bytearray(308)
    base[4:7] = bytes([1, 1, data["population"]])
    struct.pack_into("<i", base, 260, data["psych"])
    for name in data["facilities"]:
        bit = FACILITIES[name]
        base[140 + bit // 8] |= 1 << (bit % 8)

    # Common combat prototypes use weapon 0, defense plan for infantry and
    # offense plan for aircraft. Connect all vehicles into a single base stack.
    prototypes = bytearray(52 * len(KINDS))
    for i, name in enumerate(KINDS):
        pos = i * 52
        prototypes[pos + 36] = int(name == "aircraft")
        prototypes[pos + 42] = 0 if name == "aircraft" else 2
        abilities = {"clean_infantry": 0x10000, "police_infantry": 0x400000}
        struct.pack_into("<I", prototypes, pos + 32, abilities.get(name, 0))
    n = len(data["units"])
    vehicles = bytearray(52 * n)
    for i, name in enumerate(data["units"]):
        pos = i * 52
        struct.pack_into("<h", vehicles, pos + 10, KINDS.index(name))
        vehicles[pos + 14] = 1
        struct.pack_into("<hhh", vehicles, pos + 46, 0, i + 1 if i + 1 < n else -1, i - 1)
    tiles = bytearray(44 * 8)
    tiles[0], tiles[2], tiles[8] = 0x60, 1, 3 if n else 1
    stack = bytearray(0x1000)
    sp, sentinel = STACK_BASE + 0x800, PSYCH[2]
    struct.pack_into("<I", stack, sp - STACK_BASE, sentinel)
    fixture = [(STACK_BASE, stack), (BASE, base), (TILES, tiles), (PROTOTYPES, prototypes),
               (0x946A50 + 1436, bytes(1436)), (0x9A6514, b"\xff" * (4 * 64))]
    if n:
        fixture.append((VEHICLES, vehicles))

    scalars = {0x90EA30: BASE, 0x689370: 0, 0x9A64E8: 2, 0x9A64C8: n, 0x90EA34: 0,
               0x93F660: 0, 0x94A30C: TILES, 0x949870: 4, 0x949874: 4, 0x68FAF0: 2,
               0x94A379: 0, 0x94A379 + 144: 2, 0x94AE68: 1, 0x949888: 56,
               0x96CC34 + FACTION: data["support"], 0x96CC38 + FACTION: data["talent"],
               0x96CC40 + FACTION: data["police"], 0x96C9E8 + FACTION: data["difficulty"],
               0x96CC30 + FACTION: 0, 0x96DA3C + FACTION: data["faction_base_count"], 0x96CC0C + FACTION: 0}

    arrays = {0x90E904: 16, 0x90E93C: 16, **{a: 20 for a in ROWS.values()},
              **{a: 4 for a in COUNTERS.values()}, 0x96D1D8 + FACTION: 4}
    fixture.extend((addr, struct.pack("<i", value)) for addr, value in scalars.items())
    fixture.extend((addr, bytes(size)) for addr, size in arrays.items())
    mutable = [(STACK_BASE, STACK_BASE + len(stack)), (BASE + 280, BASE + 292)]
    mutable.extend((addr, addr + size) for addr, size in arrays.items())
    mutable.extend((VEHICLES + 52*i + 4, VEHICLES + 52*i + 8) for i in range(n))
    cpu = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], fixture, mutable)
    for function in (SUPPORT, PSYCH):
        cpu.run(function[1], sentinel, {"esp": sp})
        if cpu.reg("esp") != sp + 4:
            raise ProbeError(f"{function[0]} did not return on its cdecl stack")

    return {
        **{name: cpu.i32(addr) for name, addr in COUNTERS.items()},
        "vehicle_state_flags": [cpu.i32(VEHICLES + 52*i + 4) for i in range(n)],
        "psych_rows": [{name: cpu.i32(addr + 4*i) for name, addr in ROWS.items()} for i in range(5)],
        "final": {key: cpu.i32(BASE + 280 + 4*i) for i, key in enumerate(ROWS)},
    }


if __name__ == "__main__":
    sys.exit(run_contract(__file__, ALGORITHM, validate_input, probe, FUNCTIONS,
                          [ROOT / "economy/blocks.py"]))
