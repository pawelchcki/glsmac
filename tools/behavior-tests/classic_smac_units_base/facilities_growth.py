"""Observe population caps, nutrient stores and the first growth decision in Classic."""
import struct

from classic_smac.core import COST_FACTOR, FACTION_STRIDE, word
from classic_smac.economy_energy import BASE, BASE_SIZE
from classic_smac_deep.ecology_garrison import FACILITIES
from economy.blocks import Blocks
from original import ProbeError
from units_facilities.checkpoints import run_until_first
from units_facilities.growth_original import ALGORITHM, PROJECT_SITES, STATES

GOAL_FACILITY = ("pop_goal_fac", 0x504270, 0x504373)
GOAL = ("pop_goal", 0x504380, 0x50449D)
NUTRIENT = ("base_nutrient", 0x4FF0A0, 0x4FF1DD)
GROWTH = ("base_growth through first decision", 0x5044A0, 0x50494B)
FUNCTIONS = (GOAL_FACILITY, GOAL, NUTRIENT, GROWTH, COST_FACTOR, *FACILITIES)
STOPS = {
    0x504587: "starvation_notice_dispatch",
    0x504751: "boom_before_recalculation",
    0x5047BD: "stagnation_return",
    0x5048AD: "hab_limit_before_notice",
    0x504904: "normal_growth_before_recalculation",
    0x504945: "surplus_applied",
}
ACTIVE_BASE = BASE + BASE_SIZE
FACTION = 3
STACK = 0x1000000
SP = STACK + 0xC00


def prepare_machine(oracle, values):
    bases = bytearray(BASE_SIZE * 3)
    # Base 0 is another colony of faction 3. Base 1 is active. Base 2 is foreign.
    for slot, owner in enumerate((FACTION, FACTION, 6)):
        struct.pack_into("<hhB", bases, slot * BASE_SIZE, slot * 2, 0, owner)
        bases[slot * BASE_SIZE + 6] = 1
    bases[BASE_SIZE + 6] = values["population"]
    for field, offset in (("stock", 60), ("intake", 188)):
        struct.pack_into("<i", bases, BASE_SIZE + offset, values[field])
    struct.pack_into("<I", bases, BASE_SIZE + 48, STATES[values["state"]])
    for key, bit in (("creche", 2), ("hab_complex", 24), ("habitation_dome", 25)):
        if values[key]:
            bases[BASE_SIZE + 140 + bit // 8] |= 1 << (bit % 8)
    controls = {
        0x918720: ACTIVE_BASE, 0x6AAE18: 1, 0x6AAE1C: -1,
        0x9BA45C: values["hab_limit"], 0x9BA460: values["dome_limit"],
        0x95A9B8 + 1436 * FACTION: values["population_rule"],
        0x95D40C + FACTION_STRIDE * FACTION: values["growth"],
        0x95A050: PROJECT_SITES[values["ascetic_virtues"]],
        0x95A07C: PROJECT_SITES[values["cloning_vats"]],
        0x9185F0: 0, 0x918724: 0, 0x918690: 0, 0x918680: 0,  # no convoy or upkeep totals
        0x9BA42C: 2, 0x9BA440: 10, 0x9B9528: 2, 0x959FF0: 1 << FACTION,
        0x959FC8: 0,  # standard starvation notice path
    }
    fixture = [(STACK, bytes(0x1000)), (BASE, bases)]
    fixture.extend((address, word(value)) for address, value in controls.items())
    mutable = [(STACK, STACK + 0x1000), (ACTIVE_BASE + 6, ACTIVE_BASE + 7),
               (0x9185F0, 0x9185F4), (0x6AAE1C, 0x6AAE20)]
    mutable.extend((ACTIVE_BASE + offset, ACTIVE_BASE + offset + 4)
                   for offset in (60, 188, 204, 236))
    return Blocks(oracle.image, [f[1:] for f in FUNCTIONS], fixture, mutable)


def call_helper(machine, function, args):
    machine.cpu.mem_write(SP, word(GOAL[2]) + b"".join(word(value) for value in args))
    machine.run(function[1], GOAL[2], {"esp": SP})
    if machine.reg("esp") != SP + 4:
        raise ProbeError("population helper failed to return with its cdecl stack")
    return struct.unpack("<i", struct.pack("<I", machine.reg("eax")))[0]


def growth_checkpoint(machine):
    # Stop on the first *executed* checkpoint. Never choose a path from the
    # input, synthesize a call result, or skip a notification/recalculation.
    machine.cpu.mem_write(SP, word(GOAL[2]))
    address = run_until_first(machine, GROWTH[1], STOPS, {"esp": SP})
    return STOPS[address]


def observe(oracle, values):
    machine = prepare_machine(oracle, values)
    facility = call_helper(machine, GOAL_FACILITY, (1,))
    goal = call_helper(machine, GOAL, (1,))
    call_helper(machine, NUTRIENT, ())
    nutrient = {
        "growth_rating": machine.i32(0x9185F0),
        "intake": machine.i32(ACTIVE_BASE + 188),
        "consumption": machine.i32(ACTIVE_BASE + 236),
        "surplus": machine.i32(ACTIVE_BASE + 204),
        "stock": machine.i32(ACTIVE_BASE + 60),
    }
    checkpoint = growth_checkpoint(machine)
    return {
        "population_goal": goal, "required_facility_id": facility,
        "after_nutrient": nutrient,
        "growth": {"checkpoint": checkpoint, "population": struct.unpack("<b", machine.read(ACTIVE_BASE + 6, 1))[0],
                   "stock": machine.i32(ACTIVE_BASE + 60),
                   "recalculation_base_id": machine.i32(0x6AAE1C)},
    }
