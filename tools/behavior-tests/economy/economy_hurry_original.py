#!/usr/bin/env python3
"""Observe the SMAX base window's human hurry quote and confirmed payment."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))

from economy.blocks import Blocks
from original import EXECUTABLE_SHA256, IMAGE_BASE, ProbeError, load_image
from protocol import ProtocolError, load_request, write_response


ALGORITHM = "economy.base_hurry.v1"
ITEMS = (0, 1, -1, -7, -68, -70, -101, -106)
BASE = 0x97D040
FACTION_STRIDE = 0x20CC
STACK = 0x1000000
FRAME = STACK + 0xE00
WINDOW = 0x2000000
QUOTE = (0x418F4D, 0x41904B)
PARTIAL = 0x419673
FULL = 0x4196CF
PAID = 0x419743
CODE = (
    QUOTE,
    (PARTIAL, PAID),
    (0x4E4430, 0x4E46C2),  # cost_factor
    (0x5C1850, 0x5C1919), (0x5C1A06, 0x5C1A1D),  # veh_cost, predefined unit
)
LIMITS = {
    "faction_id": (1, 7), "difficulty": (0, 5), "map_size_level": (0, 4),
    "cost_rows": (1, 32), "industry": (-8, 8), "minerals": (0, 1024),
    "early_threshold": (0, 40), "faction_hurry_percent": (10, 300),
    "credits": (0, 1000000),
}


def validate(values):
    if not isinstance(values, dict) or set(values) != set(LIMITS) | {"item", "voice_built", "payment"}:
        raise ProtocolError("unexpected hurry fixture fields")
    for field, (low, high) in LIMITS.items():
        value = values[field]
        if type(value) is not int or not low <= value <= high:
            raise ProtocolError(f"{field} must be an integer in {low}..{high}")
    if type(values["item"]) is not int or values["item"] not in ITEMS:
        raise ProtocolError("unsupported hurry production item")
    if type(values["voice_built"]) is not bool:
        raise ProtocolError("voice_built must be boolean")
    payment = values["payment"]
    if payment is not None and payment != "full" and not (type(payment) is int and 0 <= payment <= 1000000):
        raise ProtocolError("payment must be null, full, or an integer credit amount")


def word(value):
    return struct.pack("<i", value)


def observe(image, values):
    validate(values)
    faction = values["faction_id"]
    offset = FACTION_STRIDE * faction
    item = values["item"]
    stack = bytearray(0x1000)
    struct.pack_into("<I", stack, FRAME - STACK - 0x20, WINDOW)
    treasury = 0x96CC00 + offset
    requested = values["payment"]
    table = 0x4E46C4
    fixture = [
        (STACK, stack), (WINDOW + 0x40B38, word(0)), (0x90EA30, word(BASE)),
        (0x689370, word(0)), (BASE + 4, bytes([faction])),
        (BASE + 0x30, word(0)), (BASE + 0x40, word(values["minerals"])),
        (BASE + 0x44, word(item)), (BASE + 0x50, word(item)), (BASE + 0x9C, word(0)),
        (0x9A64E8, word(1 << faction)), (0x9A64C4, word(values["difficulty"])),
        (0x96C9E8 + offset, word(values["difficulty"])), (0x93F660, word(0)),
        (0x949750, word(10) + word(10)), (0x94A2A0, word(values["map_size_level"])),
        (0x96CC50 + offset, word(values["industry"])),
        (table, image[table - IMAGE_BASE:table - IMAGE_BASE + 48]),
        (0x949830, word(values["early_threshold"])),
        (0x9A6590, word(0 if values["voice_built"] else -1)),
        (0x946F44 + 1436 * faction, word(values["faction_hurry_percent"])),
        (treasury, word(values["credits"]) + word(0)), (0x93A958, word(values["credits"])),
        (0x9BB598, word(requested if type(requested) is int else 0)),
    ]
    if item >= 0:
        design = 0x9AB868 + item * 52
        fixture.extend(((design + 37, bytes(1)), (design + 41, bytes((values["cost_rows"], 0))),
                        (0x94AE68, bytes([1]))))
    else:
        fixture.append((0x9A4B74 + 48 * -item, word(values["cost_rows"])))

    mutable = ((STACK, STACK + len(stack)),) + tuple(
        (address, address + 4) for address in
        (BASE + 0x30, BASE + 0x40, BASE + 0x44, BASE + 0x9C,
         WINDOW + 0x40B38, treasury, 0x93A958)
    )
    machine = Blocks(image, CODE, fixture, mutable)
    machine.run(*QUOTE, {"ebp": FRAME, "esp": STACK + 0x800, "edi": 0})
    quote = machine.reg("edi")
    target = machine.i32(FRAME - 0x24)
    if values["minerals"] > target:
        raise ProtocolError("overfunded hurry fixture")
    if requested is not None:
        if quote == 0:
            raise ProtocolError("payment requires a positive original quote")
        if requested == "full" and values["credits"] < quote:
            raise ProtocolError("full payment requires an affordable original quote")
        if type(requested) is int and requested > quote:
            raise ProtocolError("partial payment exceeds original full quote")
        # Carry the actual quote, stack locals and faction through the dialog
        # boundary. ESI at confirmation is the selected faction record offset.
        machine.run(FULL if requested == "full" else PARTIAL, PAID, {"esi": offset})
    return {
        "full_cost_energy": quote, "target_minerals": target,
        "accumulated_minerals": machine.i32(BASE + 0x40),
        "energy_credits": machine.i32(treasury),
        "partial_hurry_flag": bool(machine.i32(BASE + 0x30) & 0x40000000),
    }


def adapter_hash():
    digest = hashlib.sha256()
    for path in (Path(__file__), HARNESS / "economy/blocks.py", HARNESS / "original.py"):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        if case["algorithm"] != ALGORITHM:
            raise ProtocolError("unknown hurry contract")
        validate(case["input"])
    image = load_image(args.exe)
    results = [{"id": c["id"], "status": "ok", "output": observe(image, c["input"])} for c in cases]
    import unicorn
    write_response({
        "name": "smacx-original-base-hurry", "kind": "original-executable",
        "executable_sha256": EXECUTABLE_SHA256, "adapter_version": 1,
        "adapter_sha256": adapter_hash(), "unicorn_version": unicorn.__version__,
        "contract": ALGORITHM, "function": "BaseWin::hurry", "address": "0x00418df0",
        "quote_range": [hex(x) for x in QUOTE],
        "payment_entries": [hex(FULL), hex(PARTIAL)], "payment_stop": hex(PAID),
        "dependencies": {"veh_cost": "0x005c1850", "cost_factor": "0x004e4430"},
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ProtocolError, ProbeError, OSError) as error:
        sys.exit(f"Original hurry probe failed: {error}")
