"""Measure SMAX random-event upkeep and the two draws preceding event dispatch."""

import struct

from economy.blocks import Blocks
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields


ENTRY = 0x51F2E0
SEED = 0x9BB568
FLAGS = 0x9A64C0
SUN, DUST, FLARES = 0x9A6800, 0x9A680C, 0x9A6818
BASES = 0x97D040
STACK = 0x1000000
FUNCTIONS = (
    ("random_events (upkeep through event-index draw)", ENTRY, 0x51F5A9),
    ("random_events (early exit)", 0x522116, 0x522117),
    ("game_year", 0x5C89A0, 0x5C89B0),
    ("game_reseed", 0x6257E0, 0x6257F9),
    ("game_random", 0x625810, 0x62584F),
)
BOUNDARIES = {
    0x51F34B: "sunspots_ended", 0x51F3DD: "dust_cloud_ended",
    0x51F46A: "perihelion_ended", 0x51F4C2: "perihelion_began",
    0x51F5A2: "event_index_drawn", 0x522116: "early_exit",
}


def validate(d):
    if d["operation"] == "event_clock":
        bounds = {"turn": (0, 1000), "start_year": (2000, 2300), "sunspots": (-2000, 255),
                  "dust_cloud": (-128, 255), "solar_flares": (0, 255)}
        _fields(d, {*bounds, "operation", "perihelion", "base_events"})
        if type(d["perihelion"]) is not bool:
            raise ProtocolError("perihelion must be boolean")
        if not isinstance(d["base_events"], list) or len(d["base_events"]) > 8:
            raise ProtocolError("expected at most eight base event records")
        for row in d["base_events"]:
            _fields(row, {"flags", "turns"})
            _integer(row["flags"], 0, 0xFFFFFFFF, "flags")
            _integer(row["turns"], -1000, 1000, "turns")
    elif d["operation"] == "event_draw":
        bounds = {"turn": (0, 1000), "difficulty": (0, 5), "base_count": (0, 128),
                  "population": (1, 127), "owners": (1, 7), "flags": (0, 0xFFFFFFFF),
                  "seed": (0, 0xFFFFFFFF), "map_seed": (0, 65535)}
        _fields(d, {*bounds, "operation", "bell_curve", "upkeep"})
        if type(d["bell_curve"]) is not bool or type(d["upkeep"]) is not bool:
            raise ProtocolError("expected boolean rule switches")
    else:
        raise ProtocolError("unknown random-events operation")
    for key, (low, high) in bounds.items():
        _integer(d[key], low, high, key)
    return d


def observe(oracle, d):
    clock = d["operation"] == "event_clock"
    upkeep = clock or d["upkeep"]
    base_count = len(d["base_events"]) if clock else d["base_count"]
    bases = bytearray(base_count * 308)
    roster = [0] * 8
    for slot in range(base_count):
        owner = 1 if clock else 1 + slot % d["owners"]
        roster[owner] += 1
        row = d["base_events"][slot] if clock else {"flags": d["flags"], "turns": 10}
        bases[308 * slot + 4] = owner
        bases[308 * slot + 6] = 4 if clock else d["population"]
        struct.pack_into("<I", bases, 308 * slot + 52, row["flags"])
        struct.pack_into("<i", bases, 308 * slot + 292, row["turns"])

    esp = STACK + 0xE00
    stack = bytearray(4096)
    struct.pack_into("<II", stack, esp - STACK, 0, int(not upkeep))
    globals_ = {
        SUN: d.get("sunspots", -1), DUST: d.get("dust_cloud", 0), FLARES: d.get("solar_flares", 0),
        FLAGS: 0x100000 if d.get("perihelion") else 0,
        0x9A64D4: d["turn"], 0x94B4D0: d.get("start_year", 2100),
        0x9A649C: 0x8000 if clock or d["bell_curve"] else 0,
        0x9A64C4: d.get("difficulty", 0), 0x9A64CC: base_count,
        0x9A64E8: 0, 0x949878: d.get("map_seed", 0), SEED: d.get("seed", 0),
    }
    for owner in range(1, 8):
        globals_[0x96DA3C + owner * FACTION_STRIDE] = roster[owner]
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
                 begin=0x62584E, end=0x62584E)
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
                "base_events": [{"flags": struct.unpack("<I", machine.read(BASES + 308 * i + 52, 4))[0],
                                 "turns": machine.i32(BASES + 308 * i + 292)} for i in range(base_count)]}
    if len(rolls) > 2 or (stage == "event_index_drawn") != (len(rolls) == 2):
        raise ProbeError("unexpected number of base/event index draws")
    return {"checkpoint": stage, "base_draw": rolls[0] if rolls else None,
            "event_index": rolls[1] if len(rolls) == 2 else None,
            "final_seed": struct.unpack("<I", machine.read(SEED, 4))[0]}
