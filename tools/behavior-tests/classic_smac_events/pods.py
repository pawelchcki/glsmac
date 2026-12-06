"""Classic cdecl predicates and frame checkpoints for pods, artifacts and monoliths."""

import struct

from classic_smac import combat as layout, core
from classic_smac_combat import crt
from combat_tactical.checkpoints import Checkpoints, SP, FRAME
from planet_events.pods_original import ALGORITHM, boolean_result, word

BASES = layout.BASE_OWNER - 4
BASE_STRIDE = layout.BASE_STRIDE
VEHICLES, PROTOTYPES = layout.VEHICLES, layout.PROTOTYPES
FACTION_STRIDE = layout.FACTION_STRIDE
WEAPONS = layout.WEAPON_OFFENSE - 8
WANT_MONOLITH = ("want_monolith", 0x58FE50, 0x58FEB2)
MORALE = layout.BASIC_DEPENDENCIES[1]
FACILITY, FACILITY_BIT = layout.FACILITY_QUERY, layout.FACILITY_BIT
POD = ("goody_box artifact fallback", 0x590753, 0x5917D5)
LINK = ("enemy_move artifact decision", 0x58282D, 0x582919)
LEAP = ("valid_tech_leap", 0x5928A0, 0x5929E9)
HAS_TECH = ("has_tech", 0x5D17B0, 0x5D1815)
WEAPON_BUDGET = ("weapon_budget", 0x5959C0, 0x595A56)
STUDY = ("study_artifact selection", 0x592B2E, 0x592C53)
TECH_AVAIL = ("tech_avail", 0x5D20B0, 0x5D21F7)
FUNCTIONS = (WANT_MONOLITH, MORALE, FACILITY, FACILITY_BIT, POD, LINK, LEAP, HAS_TECH,
             WEAPON_BUDGET, STUDY, TECH_AVAIL, *crt.FUNCTIONS)


def checkpoint(oracle, entry, functions, stops, fields, stack_fields, registers, mutable=()):
    # Stack offsets at an interior Classic checkpoint are relative to its live ESP.
    locals_ = [(SP - FRAME + offset, value) for offset, value in stack_fields.items()]
    machine = Checkpoints(oracle, functions, fields, mutable, locals_=locals_)
    destination = machine.until(entry, stops, registers)
    return stops[destination], machine


def monolith(oracle, data):
    vehicle = bytearray(52)
    struct.pack_into("<I", vehicle, 4, 0x100 if data["upgraded"] else 0)
    struct.pack_into("<h", vehicle, 10, 2)
    vehicle[14], vehicle[36] = 1, data["morale"]
    struct.pack_into("<h", vehicle, 46, 0 if data["home_base"] else -1)
    base = bytearray(BASE_STRIDE)
    base[48] = 2 if data["riot"] else 0
    base[140] = 4 if data["creche"] else 0
    fixture = [
        (VEHICLES, bytes(vehicle)), (BASES, bytes(base)), (PROTOTYPES + 52 * 2 + 37, bytes([3])),
        (PROTOTYPES + 52 * 2 + 42, bytes([1])), (WEAPONS + 16 * 3 + 8, struct.pack("b", data["weapon_rating"])),
        word(layout.SOCIAL_MORALE + FACTION_STRIDE, data["social_morale"]), word(layout.FACTION_RULE_MORALE + 0x59C, data["faction_morale"]),
        word(layout.FACTION_RULE_FLAGS + 0x59C, 0x8000 if data["morale_immunity"] else 0),
    ]
    grade = oracle.execute(ALGORITHM, (0, 1, 0), fixture, function=MORALE,
                           dependencies=(FACILITY_BIT[1:],), allow_argument_writes=True)
    wants = oracle.execute(ALGORITHM, (0,), fixture, function=WANT_MONOLITH,
                           dependencies=(MORALE[1:], FACILITY_BIT[1:]))
    return {"effective_morale": grade, "wants_monolith": boolean_result(wants)}


def artifact_pod(oracle, data):
    owner = data["owner"]
    faction = owner * FACTION_STRIDE
    history = 0x95F1E8 + faction
    bases = data["bases"]
    fixture = [
        word(0x959FA4, 0x40000 if data["no_artifacts"] else 0),
        word(0x959FC8, 0x40000 if data["artifact_objective"] else 0), word(0x959FD4, len(bases)),
        word(0x95E200 + faction, sum(b[0] == owner for b in bases)),
        (0x95DA03 + faction, bytes([data["active_artifacts"]])), word(0x949308, 0),
        word(history, data["pod_awards"]), (VEHICLES + 10, struct.pack("<h", 7 if data["artifact_explorer"] else 2)),
        (PROTOTYPES + 52 * 7 + 42, bytes([12])), (PROTOTYPES + 52 * 2 + 42, bytes([1])),
    ]
    for index, (base_owner, linked) in enumerate(bases):
        record = bytearray(BASE_STRIDE)
        record[4] = base_owner
        struct.pack_into("<i", record, 48, 0x400 if linked else 0)
        fixture.append((BASES + index * BASE_STRIDE, record))
    route, machine = checkpoint(
        oracle, 0x590A2D, (POD,), {0x590753: "reroll", 0x5917D0: "spawn_call"},
        fixture, {0x10: 2, 0x14: 4, 0x18: owner, 0x1C: int(data["ocean"]), 0x2C: 0, 0x30: 0}, {"ebx": 5},
        mutable=[(history, history + 4)])
    spawn = None
    if route == "spawn_call":
        spawn = list(struct.unpack("<4i", machine.read(machine.reg("esp"), 16)))
    return {"route": route, "spawn_arguments": spawn, "pod_awards_after": machine.i32(history)}


def artifact_base(oracle, data):
    index = data["base"]
    addr = BASES + BASE_STRIDE * index
    record = bytearray(BASE_STRIDE)
    record[4] = data["owner"]
    struct.pack_into("<i", record, 48, 0x400 if data["linked"] else 0)
    record[141] = int(data["network_node"])
    for off, value in ((64, data["minerals"]), (68, -1), (80, data["production_id"]), (152, 0)):
        struct.pack_into("<i", record, off, value)
    fixture = [
        (addr, record), (VEHICLES + 10, struct.pack("<h", 7)),
        (PROTOTYPES + 7 * 52 + 41, bytes([data["unit_cost_rows"]])),
        word(0x95A06C, data["translator_base"]), (0x959FF0, bytes([1 << data["owner"] if data["human"] else 0])),
    ]
    route, machine = checkpoint(
        oracle, LINK[1], (LINK, FACILITY, FACILITY_BIT), {0x582866: "study_call", 0x5828FC: "consume_call", 0x582914: "continue"},
        fixture, {0x24: 0, 0x58: 0, 0x5C: index, 0x60: 1 << data["owner"], 0x2D4: 0}, {},
        mutable=((addr + 64, addr + 72), (addr + 152, addr + 156)))
    return {"route": route, "minerals": machine.i32(addr + 64), "previous_item": machine.i32(addr + 68),
            "mineral_snapshot": machine.i32(addr + 152),
            "call_vehicle": None if route == "continue" else machine.i32(machine.reg("esp"))}


def artifact_leap(oracle, data):
    # IDs 4 and 5 are intermediate techs with disjoint prerequisite pairs.
    rows = [{"id": i, "prerequisites": [-1, -1], "owners": 2 if data["ancestor_owners"] & (1 << i) else 0}
            for i in range(4)]
    for tech, pair in ((4, [0, 1]), (5, [2, 3]), (12, data["prerequisites"])):
        rows.append({"id": tech, "prerequisites": pair, "owners": 0})
    weapons = bytearray(16 * 21)
    for i in range(21):
        struct.pack_into("<h", weapons, i * 16 + 12, -2)
    available = data["available_weapon"]
    if available < 21:
        struct.pack_into("<bBBBh", weapons, available * 16 + 8, 2, 0, 0, 1, -1)
    candidate = (available + 1) % 26
    if candidate < 21:
        struct.pack_into("<bBBBh", weapons, candidate * 16 + 8, data["weapon_rating"], 0, 0, 1,
                         12 if data["weapon_unlock"] else -2)
    fixture = [*core.technology_fixture(rows), (WEAPONS, bytes(weapons)),
               word(0x95D1AC + FACTION_STRIDE, data["faction_rank"])]
    for i in range(4):
        fixture.append((0x9B6C40 + 12 * i, struct.pack("<h", 12 if i == 2 and data["reactor_unlock"] else -2)))
    result = oracle.execute(ALGORITHM, (12, 1), fixture, function=LEAP,
                            dependencies=(HAS_TECH[1:], WEAPON_BUDGET[1:]), instruction_limit=6000)
    return {"valid_tech_leap": boolean_result(result)}


def artifact_study(oracle, data):
    owner = data["owner"]
    flags_addr = 0x95D1A8 + owner * FACTION_STRIDE
    rows = []
    for index, (tech, pair) in enumerate(((0, [-1, -1]), (1, [-1, -1]), (2, [0, -1]),
                                          (12, [0, 1]), (39, [2, 12]), (80, [1, -1]))):
        enabled = index < 2 or data["enabled"] & (1 << (index - 2))
        rows.append({"id": tech, "prerequisites": pair if enabled else [-2, -2],
                     "owners": (1 << owner) if data["ownership"] & (1 << index) else 0})
    fixture = [*core.technology_fixture(rows), word(flags_addr, data["player_flags"]),
               *crt.fixture(data["seed"])]
    mutable = [(flags_addr, flags_addr + 4), *crt.MUTABLE]
    base = data["base"]
    base_flags = BASES + base * BASE_STRIDE + 48
    if base >= 0:
        fixture.append(word(base_flags, 0x400 if data["linked"] else 0))
        mutable.append((base_flags, base_flags + 4))
    machine = Checkpoints(oracle, (STUDY, HAS_TECH, TECH_AVAIL, *crt.FUNCTIONS), fixture, mutable)
    crt.install(machine)
    stop = machine.until(STUDY[1], (0x592C4A, 0x592C52), {"esi": base, "ebp": owner})
    award = machine.args(4) if stop == 0x592C4A else None
    return {"award_arguments": award, "player_flags": machine.i32(flags_addr),
            "base_flags": machine.i32(base_flags) if base >= 0 else None,
            "seed_after": struct.unpack("<I", machine.read(crt.SEED, 4))[0]}


def observe(oracle, data):
    operations = {"monolith": monolith, "artifact_pod": artifact_pod,
                  "artifact_base": artifact_base, "artifact_leap": artifact_leap, "artifact_study": artifact_study}
    return operations[data["query"]](oracle, data)
