"""Record original population goals, nutrient accounting, and growth decision checkpoints."""

import struct

from combat.trace_runner import run_adapter
from economy.blocks import Blocks
from original import FACTION_STRIDE, ProbeError, _fields, _integer
from protocol import ProtocolError
from units_facilities.checkpoints import run_until_first


ALGORITHM = "base.nutrient_growth_decision.v1"
GOAL_FACILITY = ("pop_goal_fac", 0x4EEF80, 0x4EF087)
GOAL = ("pop_goal", 0x4EF090, 0x4EF1B2)
NUTRIENT = ("base_nutrient", 0x4E9B70, 0x4E9CAD)
GROWTH = ("base_growth through first decision", 0x4EF1C0, 0x4EF6DA)
FUNCTIONS = (GOAL_FACILITY, GOAL, NUTRIENT, GROWTH,
             ("cost_factor (human, base nutrients)", 0x4E4430, 0x4E45B3),
             ("has_fac", 0x421670, 0x4216E9),
             ("facility bitfield", 0x50BA00, 0x50BA27))
STOPS = {
    0x4EF2D9: "starvation_notice_dispatch",
    0x4EF4A5: "boom_before_recalculation",
    0x4EF50D: "stagnation_return",
    0x4EF60A: "hab_limit_before_notice",
    0x4EF695: "normal_growth_before_recalculation",
    0x4EF6D4: "surplus_applied",
}
BASE = 0x97D040
BASE_SIZE = 308
ACTIVE_BASE = BASE + BASE_SIZE
FACTION = 3
STACK = 0x1000000
SP = STACK + 0xC00
# The complete cdecl helpers return to this mapped stop address.
RETURN = GOAL[2]
LIMITS = {"population": (1, 127), "growth": (-6, 8), "population_rule": (-4, 4),
          "intake": (0, 512), "stock": (-32, 4096), "hab_limit": (2, 20),
          "dome_limit": (3, 64)}
BOOLEANS = ("hab_complex", "habitation_dome", "creche")
PROJECTS = ("ascetic_virtues", "cloning_vats")
PROJECT_SITES = {"absent": -1, "local": 1, "own_elsewhere": 0, "foreign": 2}
STATES = {"ordinary": 0, "riot": 2, "golden_age": 4}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown growth algorithm")
    values = case["input"]
    _fields(values, {*LIMITS, *BOOLEANS, *PROJECTS, "state"})
    for key, (low, high) in LIMITS.items():
        _integer(values[key], low, high, key)
    if values["dome_limit"] <= values["hab_limit"]:
        raise ProtocolError("dome_limit must exceed hab_limit")
    for key in BOOLEANS:
        if type(values[key]) is not bool:
            raise ProtocolError(f"{key} must be boolean")
    for key, choices in (("state", STATES), *((key, PROJECT_SITES) for key in PROJECTS)):
        if not isinstance(values[key], str) or values[key] not in choices:
            raise ProtocolError(f"unsupported {key}")
    return values


def word(value):
    return struct.pack("<i", value)


def prepare_machine(oracle, values):
    bases = bytearray(BASE_SIZE * 3)
    # Base 0 is another colony of faction 3. Base 1 is active. Base 2 is foreign.
    for slot, owner in enumerate((FACTION, FACTION, 6)):
        struct.pack_into("<hhB", bases, slot * BASE_SIZE, slot * 2, 0, owner)
        bases[slot * BASE_SIZE + 6] = 1
    bases[BASE_SIZE + 6] = values["population"]
    for field, offset in (("stock", 60), ("intake", 192)):
        struct.pack_into("<i", bases, BASE_SIZE + offset, values[field])
    struct.pack_into("<I", bases, BASE_SIZE + 48, STATES[values["state"]])
    for key, bit in (("creche", 2), ("hab_complex", 24), ("habitation_dome", 25)):
        if values[key]:
            bases[BASE_SIZE + 140 + bit // 8] |= 1 << (bit % 8)
    controls = {
        0x90EA30: ACTIVE_BASE, 0x689370: 1, 0x689374: -1,
        0x94976C: values["hab_limit"], 0x949770: values["dome_limit"],
        0x946F40 + 1436 * FACTION: values["population_rule"],
        0x96CC44 + FACTION_STRIDE * FACTION: values["growth"],
        0x9A6548: PROJECT_SITES[values["ascetic_virtues"]],
        0x9A6574: PROJECT_SITES[values["cloning_vats"]],
        0x90E918: 0, 0x90EA34: 0, 0x90E93C: 0, 0x90E904: 0,  # no convoy or upkeep totals
        0x94973C: 2, 0x949750: 10, 0x94A2A0: 2, 0x9A64E8: 1 << FACTION,
        0x9A64C0: 0, 0x946F58 + 1436 * FACTION: 0,  # standard starvation notice path
    }
    fixture = [(STACK, bytes(0x1000)), (BASE, bases)]
    fixture.extend((address, word(value)) for address, value in controls.items())
    mutable = [(STACK, STACK + 0x1000), (ACTIVE_BASE + 6, ACTIVE_BASE + 7),
               (0x90E918, 0x90E91C), (0x689374, 0x689378)]
    mutable.extend((ACTIVE_BASE + offset, ACTIVE_BASE + offset + 4)
                   for offset in (60, 192, 208, 240))
    return Blocks(oracle.image, [f[1:] for f in FUNCTIONS], fixture, mutable)


def call_helper(machine, function, args):
    machine.cpu.mem_write(SP, word(RETURN) + b"".join(word(value) for value in args))
    machine.run(function[1], RETURN, {"esp": SP})
    if machine.reg("esp") != SP + 4:
        raise ProbeError("population helper failed to return with its cdecl stack")
    return struct.unpack("<i", struct.pack("<I", machine.reg("eax")))[0]


def growth_checkpoint(machine):
    # Stop on the first *executed* checkpoint. Never choose a path from the
    # input, synthesize a call result, or skip a notification/recalculation.
    machine.cpu.mem_write(SP, word(RETURN))
    address = run_until_first(machine, GROWTH[1], STOPS, {"esp": SP})
    return STOPS[address]


def observe(oracle, values):
    machine = prepare_machine(oracle, values)
    facility = call_helper(machine, GOAL_FACILITY, (1,))
    goal = call_helper(machine, GOAL, (1,))
    call_helper(machine, NUTRIENT, ())
    nutrient = {
        "growth_rating": machine.i32(0x90E918),
        "intake": machine.i32(ACTIVE_BASE + 192),
        "consumption": machine.i32(ACTIVE_BASE + 240),
        "surplus": machine.i32(ACTIVE_BASE + 208),
        "stock": machine.i32(ACTIVE_BASE + 60),
    }
    checkpoint = growth_checkpoint(machine)
    return {
        "population_goal": goal, "required_facility_id": facility,
        "after_nutrient": nutrient,
        "growth": {"checkpoint": checkpoint, "population": struct.unpack("<b", machine.read(ACTIVE_BASE + 6, 1))[0],
                   "stock": machine.i32(ACTIVE_BASE + 60),
                   "recalculation_base_id": machine.i32(0x689374)},
    }


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
