#!/usr/bin/env python3
"""Observe the base-radius terraforming accumulator and base_minerals on GOG SMAX."""

from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from economy.blocks import Blocks
from economy.reference_runner import run_contract
from original import IMAGE_BASE, STACK_BASE, ProbeError, _fields, _integer
from protocol import ProtocolError

ALGORITHM = "economy.base_eco_damage.v1"
TERRAFORM = ("base_yield, final 21-square terraforming scan", 0x4E934C, 0x4E9544)
MINERALS = ("base_minerals", 0x4E9CB0, 0x4EA1EF)
FACILITY = ("has_fac_built", 0x421670, 0x4216E9)
BIT = ("facility bitfield", 0x50BA00, 0x50BA27)
POPCOUNT = ("bit count", 0x50BA30, 0x50BA4E)
FUNCTIONS = (TERRAFORM, MINERALS, FACILITY, BIT, POPCOUNT)
BASE = 0x97D040
FACTION = 0x20CC  # slot 1 stride
TILES = 0x9F0000
FACILITIES = {"tree_farm": 13, "hybrid_forest": 14, "robotic_assembly_plant": 19,
              "nanoreplicator": 20, "quantum_converter": 21, "genejack_factory": 22,
              "centauri_preserve": 31, "temple_of_planet": 32}
ITEMS = {"road": 0x4, "magtube": 0x8, "mine": 0x10, "solar": 0x40, "farm": 0x8000,
         "soil_enricher": 0x80000, "forest": 0x200000, "condenser": 0x400000,
         "echelon_mirror": 0x800000, "thermal_borehole": 0x1000000}
LIMITS = {"minerals": (0, 200), "clean_mineral_modifier": (0, 64), "planet": (-6, 6),
          "difficulty": (0, 5), "native_life": (0, 2), "tech_ranking": (0, 180),
          "transcendent_techs": (0, 89), "convoy_in": (0, 16), "convoy_out": (0, 16),
          "unit_upkeep": (0, 32)}
OUTPUTS = {"mineral_intake": 196, "mineral_consumption": 244, "mineral_inefficiency": 228,
           "mineral_surplus": 212, "final_mineral_surplus": 152, "eco_damage": 72}


def names(values, choices):
    if (type(values) is not list or any(type(v) is not str or v not in choices for v in values)
            or len(values) != len(set(values))):
        raise ProtocolError("expected a list of distinct supported names")


def validate_input(data):
    _fields(data, {*LIMITS, "facilities", "tiles"})
    for key, (low, high) in LIMITS.items():
        _integer(data[key], low, high, key)
    if data["transcendent_techs"] > data["tech_ranking"]:
        raise ProtocolError("transcendent count exceeds research ranking")
    names(data["facilities"], FACILITIES)
    if type(data["tiles"]) is not list or len(data["tiles"]) > 21:
        raise ProtocolError("expected at most 21 radius tiles")
    seen = set()
    for tile in data["tiles"]:
        _fields(tile, {"slot", "items", "worked"})
        _integer(tile["slot"], 0, 20, "slot")
        if tile["slot"] in seen or type(tile["worked"]) is not bool:
            raise ProtocolError("duplicate radius slot or invalid worked flag")
        seen.add(tile["slot"])
        names(tile["items"], ITEMS)


def probe(oracle, data):
    base = bytearray(308)
    struct.pack_into("<hhBBB", base, 0, 8, 8, 1, 1, 8)
    struct.pack_into("<i", base, 196, data["minerals"])
    for name in data["facilities"]:
        bit = FACILITIES[name]
        base[140 + bit // 8] |= 1 << (bit % 8)

    # Read the radius ordering from the verified local PE for both fixture placement
    # and the original loop. Only names and synthetic square contents are stored.
    offsets = []
    for address in (0x66EFBC, 0x66F440):
        offsets.append((address, oracle.image[address - IMAGE_BASE:address - IMAGE_BASE + 21 * 4]))
    dx, dy = [struct.unpack("<21i", values) for _, values in offsets]
    tiles = bytearray(16 * 8 * 44)
    worked = 0
    for tile in data["tiles"]:
        slot = tile["slot"]
        x, y = 8 + dx[slot], 8 + dy[slot]
        if tile["worked"]:
            worked |= 1 << slot
        items = sum(ITEMS[name] for name in tile["items"])
        struct.pack_into("<I", tiles, (y * 8 + x // 2) * 44 + 8, items)
    struct.pack_into("<I", base, 120, worked)
    globals_ = {
        0x90EA30: BASE, 0x689370: 0, 0x949870: 16, 0x949874: 16, 0x68FAF0: 8,
        0x94988C: 1, 0x94A30C: TILES, 0x90E940: data["convoy_in"],
        0x90E908: data["convoy_out"], 0x90E91C: data["unit_upkeep"],
        0x96CE44 + FACTION: data["clean_mineral_modifier"], 0x96D1EC + FACTION: 0,
        0x96CC48 + FACTION: data["planet"], 0x96C9E8 + FACTION: data["difficulty"],
        0x96CD3C + FACTION: data["tech_ranking"], 0x96CD48 + FACTION: data["transcendent_techs"],
        0x94A2B8: data["native_life"], 0x9A64E8: 2, 0x94987C: 0, 0x9502E0: 1,
        0x96CBB8 + FACTION: 0, 0x94613C: 0, 0x9A64C0: 0,
        0x9A6584: -1, 0x9A6588: -1, 0x9A6554: -1, 0x9A6590: -1, 0x9A6580: -1,
    }
    stack = bytearray(0x1000)
    # A cdecl return sentinel follows the end of the terraforming observation.
    sentinel = TERRAFORM[2]
    frame = STACK_BASE + 0x800
    sp = STACK_BASE + 0x900
    struct.pack_into("<I", stack, sp - STACK_BASE, sentinel)
    fixture = [(BASE, base), (TILES, tiles), (STACK_BASE, stack), *offsets]
    fixture.extend((addr, struct.pack("<i", value)) for addr, value in globals_.items())
    mutable = [(STACK_BASE, STACK_BASE + len(stack))]
    mutable.extend((BASE + offset, BASE + offset + 4) for offset in OUTPUTS.values())
    cpu = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], fixture, mutable)
    cpu.run(TERRAFORM[1], sentinel, {"ebp": frame, "esp": frame - 0x100})
    weighted = cpu.i32(BASE + 72)
    cpu.run(MINERALS[1], sentinel, {"esp": sp})
    if cpu.reg("esp") != sp + 4:
        raise ProbeError("base_minerals did not return on its cdecl stack")
    return {"terraform_weight": weighted, **{k: cpu.i32(BASE + v) for k, v in OUTPUTS.items()}}


if __name__ == "__main__":
    sys.exit(run_contract(__file__, ALGORITHM, validate_input, probe, FUNCTIONS,
                          [ROOT / "economy/blocks.py"]))
