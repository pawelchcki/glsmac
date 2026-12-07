"""Observe the Classic base window's price and its confirmed payment stores."""

import struct

from economy.blocks import Blocks
from economy.economy_hurry_original import word
from protocol import ProtocolError
from classic_smac.economy_energy import BASE
from classic_smac.economy_social import FACTION_STRIDE, PROFILE_STRIDE
from classic_smac.runtime import IMAGE_BASE

ITEMS = (0, 1, -1, -7, -68, -70)
QUOTE, QUOTED = 0x41EFD7, 0x41F0DD
PARTIAL, FULL, PAID = 0x41F7B2, 0x41F808, 0x41F87A
FUNCTIONS = (("BaseWin hurry quote", QUOTE, QUOTED), ("BaseWin confirmed payment", PARTIAL, PAID),
             ("cost_factor", 0x4F9D60, 0x4F9FDB), ("veh_cost predefined", 0x5D9810, 0x5D985C),
             ("veh_cost return", 0x5D9960, 0x5D9974))
STACK, WINDOW = 0x1000000, 0x2000000
SP = STACK + 0x800
SWITCH = 0x4F9FDC


def observe(oracle, data):
    owner = data["faction_id"]
    faction = owner * FACTION_STRIDE
    treasury = 0x95D3C8 + faction
    item = data["item"]
    payment = data["payment"]
    stack = bytearray(4096)
    struct.pack_into("<I", stack, SP - STACK + 0x24, WINDOW)
    fixture = [
        (STACK, stack), (WINDOW + 0x3FF68, word(0)), (0x918720, word(BASE)), (0x6AAE18, word(0)),
        (BASE + 4, bytes([owner])), (BASE + 0x30, word(0)), (BASE + 0x40, word(data["minerals"])),
        (BASE + 0x44, word(item)), (BASE + 0x50, word(item)), (BASE + 0x98, word(0)),
        (0x959FF0, word(1 << owner)), (0x959FCC, word(data["difficulty"])),
        (0x95D1B0 + faction, word(data["difficulty"])), (0x949308, word(0)),
        (0x9BA440, word(10) * 2), (0x9B9528, word(data["map_size_level"])),
        (0x95D418 + faction, word(data["industry"])),
        (SWITCH, oracle.image[SWITCH - IMAGE_BASE:SWITCH - IMAGE_BASE + 48]),
        (0x9BA520, word(data["early_threshold"])), (0x95A098, word(0 if data["voice_built"] else -1)),
        (0x95A9BC + PROFILE_STRIDE * owner, word(data["faction_hurry_percent"])),
        (treasury, word(data["credits"]) + word(0)), (0x944620, word(data["credits"])),
        (0x9C39A4, word(payment if type(payment) is int else 0)),
    ]
    if item >= 0:
        fixture.append((0x9B0211 + 52 * item, bytes((data["cost_rows"], 0))))
    else:
        fixture.append((0x96E43C + 48 * -item, word(data["cost_rows"])))
    mutable = [(STACK, STACK + len(stack))]
    mutable.extend((address, address + 4) for address in
                   (BASE + 0x30, BASE + 0x40, BASE + 0x44, BASE + 0x98, WINDOW + 0x3FF68, treasury, 0x944620))
    machine = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], fixture, mutable)
    machine.run(QUOTE, QUOTED, {"esp": SP, "edi": 0})
    quote, target = machine.reg("edi"), machine.i32(SP + 0x20)
    if data["minerals"] > target:
        raise ProtocolError("overfunded hurry fixture")
    if payment is not None:
        if not quote or (payment == "full" and data["credits"] < quote) or (type(payment) is int and payment > quote):
            raise ProtocolError("payment outside the observed original quote")
        machine.run(FULL if payment == "full" else PARTIAL, PAID, {"esi": faction, "ebx": WINDOW})
    return {"full_cost_energy": quote, "target_minerals": target, "accumulated_minerals": machine.i32(BASE + 0x40),
            "energy_credits": machine.i32(treasury), "partial_hurry_flag": bool(machine.i32(BASE + 0x30) & 0x40000000)}
