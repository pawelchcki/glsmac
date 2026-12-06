"""Measure Classic random-event upkeep and the two draws preceding event dispatch."""

import struct

from economy.blocks import Blocks
from classic_smac.combat import BASE_STRIDE, FACTION_STRIDE
from original import ProbeError


ENTRY = 0x5348F0
SEED = 0x9C3974
FLAGS = 0x959FC8
SUN, DUST, FLARES = 0x95A28C, 0x95A298, 0x95A2A4
BASES = 0x96F1B0
STACK = 0x1000000
FUNCTIONS = (
    ("random_events (upkeep through event-index draw)", ENTRY, 0x534BB3),
    ("random_events (early exit)", 0x53772B, 0x53772C),
    ("game_year", 0x5E03A0, 0x5E03AD),
    ("game_reseed", 0x6330C0, 0x6330D9),
    ("game_random", 0x6330F0, 0x63312F),
)
BOUNDARIES = {
    0x53495A: "sunspots_ended", 0x5349E3: "dust_cloud_ended",
    0x534A6F: "perihelion_ended", 0x534AC9: "perihelion_began",
    0x534BAC: "event_index_drawn", 0x53772B: "early_exit",
}


def observe(oracle, d):
    clock = d["operation"] == "event_clock"
    upkeep = clock or d["upkeep"]
    base_count = len(d["base_events"]) if clock else d["base_count"]
    bases = bytearray(base_count * BASE_STRIDE)
    roster = [0] * 8
    for slot in range(base_count):
        owner = 1 if clock else 1 + slot % d["owners"]
        roster[owner] += 1
        row = d["base_events"][slot] if clock else {"flags": d["flags"], "turns": 10}
        bases[BASE_STRIDE * slot + 4] = owner
        bases[BASE_STRIDE * slot + 6] = 4 if clock else d["population"]
        struct.pack_into("<I", bases, BASE_STRIDE * slot + 52, row["flags"])
        struct.pack_into("<i", bases, BASE_STRIDE * slot + 288, row["turns"])

    esp = STACK + 0xE00
    stack = bytearray(4096)
    struct.pack_into("<II", stack, esp - STACK, 0, int(not upkeep))
    globals_ = {
        SUN: d.get("sunspots", -1), DUST: d.get("dust_cloud", 0), FLARES: d.get("solar_flares", 0),
        FLAGS: 0x100000 if d.get("perihelion") else 0,
        0x959FDC: d["turn"], 0x959F10: d.get("start_year", 2100),
        0x959FA4: 0x8000 if clock or d["bell_curve"] else 0,
        0x959FCC: d.get("difficulty", 0), 0x959FD4: base_count,
        0x959FF0: 0, 0x9B8B00: d.get("map_seed", 0), SEED: d.get("seed", 0),
    }
    for owner in range(1, 8):
        globals_[0x95E200 + owner * FACTION_STRIDE] = roster[owner]
    fixture = [(STACK, stack)] + [(addr, struct.pack("<I", value & 0xFFFFFFFF))
                                  for addr, value in globals_.items()]
    mutable = [(STACK, STACK + len(stack)), *((a, a + 4) for a in (SUN, DUST, FLARES, FLAGS, SEED))]
    if bases:
        fixture.append((BASES, bases))
        mutable.append((BASES, BASES + len(bases)))
    machine = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], fixture, mutable)
    cpu = machine.cpu
    cpu.reg_write(machine.registers.UC_X86_REG_ESP, esp)
    rolls = []
    cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda *_: rolls.append(machine.reg("eax")),
                 begin=0x63312E, end=0x63312E)
    for address in BOUNDARIES:
        cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda *_: cpu.emu_stop(), begin=address, end=address)
    try:
        cpu.emu_start(ENTRY, 0, timeout=1_000_000, count=20_000)
    except machine.uc.UcError as error:
        raise ProbeError(f"random_events stopped at {machine.reg('eip'):#x}: {error}") from error
    if machine.failure or machine.reg("eip") not in BOUNDARIES:
        raise ProbeError(machine.failure or "random_events did not reach a declared boundary")
    stage = BOUNDARIES[machine.reg("eip")]
    if clock:
        return {"checkpoint": stage, "solar_flares": machine.i32(FLARES), "sunspots": machine.i32(SUN),
                "dust_cloud": machine.i32(DUST), "perihelion": bool(machine.i32(FLAGS) & 0x100000),
                "base_events": [{"flags": struct.unpack("<I", machine.read(BASES + BASE_STRIDE * i + 52, 4))[0],
                                 "turns": machine.i32(BASES + BASE_STRIDE * i + 288)} for i in range(base_count)]}
    if len(rolls) > 2 or (stage == "event_index_drawn") != (len(rolls) == 2):
        raise ProbeError("unexpected number of base/event index draws")
    return {"checkpoint": stage, "base_draw": rolls[0] if rolls else None,
            "event_index": rolls[1] if len(rolls) == 2 else None,
            "final_seed": struct.unpack("<I", machine.read(SEED, 4))[0]}
