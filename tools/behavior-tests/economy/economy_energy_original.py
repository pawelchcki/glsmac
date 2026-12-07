#!/usr/bin/env python3
"""Trace the original base energy computation up to its citizen-mood call."""
import argparse
import hashlib
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from economy.blocks import Blocks
from original import FACTION_STRIDE, ProbeError, load_image, EXECUTABLE_SHA256
from protocol import ProtocolError, load_request, write_response

ALGORITHM = "economy.base_energy_allocation.v1"
FACILITIES = {
    "childrens_creche": 2, "energy_bank": 7, "network_node": 8, "biology_lab": 9,
    "hologram_theatre": 11, "tree_farm": 13, "hybrid_forest": 14,
    "fusion_lab": 15, "quantum_lab": 16, "research_hospital": 17, "nanohospital": 18,
}
ENTRY = 0x4EB560
AFTER_SPLIT = 0x4EBA5A
AFTER_FACILITIES = 0x4EC16D
BEFORE_MOOD = 0x4EC39A
CODE = ((ENTRY, BEFORE_MOOD), (0x4EA1F0, 0x4EA495),
        (0x50BA00, 0x50BA27), (0x644F3A, 0x644F45))
BASE = 0x97D040
FACTIONS = 0x96C9E0
STACK = 0x1000000
COMMERCE = (0x90EA10, 0x90E964)
TOTALS = {"economy": 0x100, "psych": 0x104, "labs": 0x108}


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ProtocolError(f"{name} must be an integer in {low}..{high}")


def validate_input(data):
    fields = {"width", "flat", "base_xy", "hq_xy", "faction_id", "efficiency",
              "intake", "convoy_in", "convoy_out", "psych_tenths", "labs_tenths", "facilities"}
    if not isinstance(data, dict) or set(data) != fields:
        raise ProtocolError("incorrect base energy fixture fields")
    integer(data["width"], 16, 256, "width")
    if data["width"] % 2 or type(data["flat"]) is not bool:
        raise ProtocolError("width must be even and flat must be boolean")
    for field in ("base_xy", "hq_xy"):
        point = data[field]
        if field == "hq_xy" and point is None:
            continue
        if not isinstance(point, list) or len(point) != 2:
            raise ProtocolError(f"{field} must have two coordinates")
        integer(point[0], 0, data["width"] - 1, "x")
        integer(point[1], 0, 127, "y")
        if (point[0] - point[1]) % 2:
            raise ProtocolError(f"{field} has invalid tile parity")
    integer(data["faction_id"], 1, 7, "faction_id")
    integer(data["efficiency"], -6, 8, "efficiency")
    integer(data["intake"], 0, 12000, "intake")
    for field in ("convoy_in", "convoy_out"):
        integer(data[field], 0, 128, field)
    integer(data["psych_tenths"], 0, 10, "psych_tenths")
    integer(data["labs_tenths"], 0, 10 - data["psych_tenths"], "labs_tenths")
    facilities = data["facilities"]
    if (not isinstance(facilities, list) or any(type(f) is not str or f not in FACILITIES
                                                 for f in facilities)
            or len(facilities) != len(set(facilities))):
        raise ProtocolError("facilities must be a list of distinct supported names")


def word(value):
    return struct.pack("<i", value)


def fixture(data):
    owner = data["faction_id"]
    coords = [data["base_xy"]]
    if data["hq_xy"] is not None and data["hq_xy"] != coords[0]:
        coords.append(data["hq_xy"])
    bases = bytearray(308 * len(coords))
    for index, (x, y) in enumerate(coords):
        offset = 308 * index
        struct.pack_into("<hhBBB", bases, offset, x, y, owner, owner, 1)
        if [x, y] == data["hq_xy"]:
            bases[offset + 140] |= 2
    for name in data["facilities"]:
        facility_id = FACILITIES[name]
        bases[140 + facility_id // 8] |= 1 << (facility_id % 8)
    for offset in (0xB8, 0xC8):
        struct.pack_into("<i", bases, offset, data["intake"])
    factions = bytearray(8 * FACTION_STRIDE)
    for address, value in ((0x96CC30, data["efficiency"]), (0x96CD04, data["psych_tenths"]),
                           (0x96CD08, data["labs_tenths"])):
        struct.pack_into("<i", factions, address - FACTIONS + owner * FACTION_STRIDE, value)
    fields = (
        (0x689370, 0), (0x90EA30, BASE), (0x90EA34, 0), (0x9A64CC, len(coords)),
        (0x949870, data["width"]), (0x68FAF0, data["width"] // 2),
        (0x94988C, int(data["flat"])), (0x9A6488, 1),
        (0x90E944, data["convoy_in"]), (0x90E90C, data["convoy_out"]),
        (0x946F2C + 1436 * owner, 0), (0x946F58 + 1436 * owner, 0),
    )
    readonly = [(address, word(value)) for address, value in fields]
    # All secret projects unbuilt. Diplomacy and faction auxiliary fields zero.
    readonly += [(0x9A6514, word(-1) * 64), (FACTIONS, factions)]
    writable = [(BASE, bases), (STACK, bytes(512))]
    writable.extend((address, bytes(7 * 4)) for address in COMMERCE)
    mutable = [(BASE + offset, BASE + offset + size) for offset, size in
               ((0xC8, 4), (0xD8, 4), (0xE8, 4), (0xF8, 4), (0x100, 16))]
    mutable.extend((address, address + len(blob)) for address, blob in writable[1:])
    return readonly + writable, mutable


def observe(image, data):
    validate_input(data)
    initial, mutable = fixture(data)
    cpu = Blocks(image, CODE, initial, mutable)

    def totals():
        return {name: cpu.i32(BASE + offset) for name, offset in TOTALS.items()}

    cpu.run(ENTRY, AFTER_SPLIT, {"esp": STACK + 508})
    output = {"intake": cpu.i32(BASE + 0xC8), "consumption": cpu.i32(BASE + 0xF8),
              "inefficiency": cpu.i32(BASE + 0xE8), "surplus": cpu.i32(BASE + 0xD8),
              "allocation": totals()}
    cpu.run(AFTER_SPLIT, AFTER_FACILITIES)
    output["with_facilities"] = totals()
    cpu.run(AFTER_FACILITIES, BEFORE_MOOD)
    output["final"] = totals()
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        if case["algorithm"] != ALGORITHM:
            raise ProtocolError("unknown energy contract")
        validate_input(case["input"])
    image = load_image(args.exe)
    import unicorn
    reference = {
        "name": "smacx-original-base-energy", "kind": "original-executable",
        "executable_sha256": EXECUTABLE_SHA256, "adapter_version": 1,
        "engine": "unicorn", "engine_version": unicorn.__version__,
        "source_sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in
            (Path(__file__), ROOT / "economy/blocks.py")
        },
        "contract": ALGORITHM, "entry": hex(ENTRY),
        "checkpoints": [hex(x) for x in (AFTER_SPLIT, AFTER_FACILITIES, BEFORE_MOOD)],
    }
    write_response(reference, [{"id": c["id"], "status": "ok", "output": observe(image, c["input"])}
                               for c in cases])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProbeError, ProtocolError) as error:
        sys.exit(f"Original base energy trace failed: {error}")
