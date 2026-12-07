"""Bounded SMAX monolith, Unity pod and Alien Artifact observations."""

import struct

from combat.trace_runner import run_adapter
from economy.blocks import Blocks
from original import FACTION_STRIDE, OriginalOracle, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "planet_events.pods.v1"
WANT_MONOLITH = ("want_monolith", 0x579F80, 0x579FE6)
MORALE = ("morale_veh", 0x5C0E40, 0x5C1143)
FACILITY = ("has_fac", 0x421670, 0x4216E9)
FACILITY_BIT = ("facility bitfield", 0x50BA00, 0x50BA27)
POD = ("goody_box (production fallback and artifact award)", 0x57A8D2, 0x57B985)
LINK = ("enemy_move (at-base artifact decision)", 0x56D009, 0x56D0E4)
LEAP = ("valid_tech_leap", 0x57CE50, 0x57CF9E)
HAS_TECH = ("has_tech", 0x5B9F20, 0x5B9F89)
WEAPON_BUDGET = ("weapon_budget", 0x57F0B0, 0x57F142)
STUDY = ("study_artifact (state changes and technology selection)", 0x57D0B7, 0x57D1E8)
TECH_AVAIL = ("tech_avail", 0x5BAC20, 0x5BADBF)
RAND = ("CRT rand", 0x64601D, 0x64603F)
GETPTD = 0x6491C3
THREAD = 0x009EF000
FUNCTIONS = (STUDY, TECH_AVAIL, RAND, WANT_MONOLITH, MORALE, FACILITY, FACILITY_BIT, POD, LINK, LEAP, HAS_TECH, WEAPON_BUDGET)
BASES, PROTOTYPES, VEHICLES = 0x97D040, 0x9AB868, 0x952828
WEAPONS = 0x94AE60
FRAME = 0x01000300

BOUNDS = {
    "monolith": {"morale": (0, 6), "social_morale": (-5, 5), "faction_morale": (-3, 3),
                 "weapon_rating": (-1, 16)},
    "artifact_pod": {"owner": (1, 7), "active_artifacts": (0, 255), "pod_awards": (0, 255)},
    "artifact_base": {"owner": (1, 7), "base": (0, 7), "translator_base": (-1, 7),
                      "production_id": (-133, 63), "minerals": (0, 32767), "unit_cost_rows": (0, 255)},
    "artifact_study": {"owner": (1, 7), "base": (-1, 7), "player_flags": (0, 0xFFFF),
                       "ownership": (0, 63), "enabled": (0, 15), "seed": (0, 0xFFFFFFFF)},
    "artifact_leap": {"faction_rank": (0, 7), "ancestor_owners": (0, 15),
                      "weapon_rating": (1, 127), "available_weapon": (0, 25)},
}
SWITCHES = {
    "monolith": ("upgraded", "home_base", "riot", "creche", "brood_pit", "morale_immunity"),
    "artifact_pod": ("ocean", "no_artifacts", "artifact_objective", "artifact_explorer"),
    "artifact_base": ("network_node", "linked", "human"),
    "artifact_study": ("linked", "expansion"),
    "artifact_leap": ("reactor_unlock", "weapon_unlock"),
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported pod/monolith/artifact contract")
    data = case["input"]
    query = data.get("query")
    if type(query) is not str or query not in BOUNDS:
        raise ProtocolError("unknown pod/monolith/artifact query")
    extras = {"artifact_pod": {"bases"}, "artifact_leap": {"prerequisites"}}.get(query, set())
    _fields(data, {"query", *BOUNDS[query], *SWITCHES[query], *extras})
    for key, (low, high) in BOUNDS[query].items():
        _integer(data[key], low, high, key)
    if any(type(data[key]) is not bool for key in SWITCHES[query]):
        raise ProtocolError("fixture switches must be boolean")
    if query == "artifact_study" and data["base"] == -1 and data["linked"]:
        raise ProtocolError("absent base cannot already be linked")
    if query == "artifact_pod":
        bases = data["bases"]
        if not isinstance(bases, list) or len(bases) > 24:
            raise ProtocolError("expected at most 24 base records")
        for base in bases:
            if not isinstance(base, list) or len(base) != 2 or type(base[1]) is not bool:
                raise ProtocolError("each base needs [owner, linked]")
            _integer(base[0], 1, 7, "base owner")
    if query == "artifact_leap":
        prereqs = data["prerequisites"]
        if (not isinstance(prereqs, list) or len(prereqs) != 2
                or any(type(i) is not int or i not in (-2, -1, 4, 5) for i in prereqs)):
            raise ProtocolError("expected two disabled, absent, or fixture technology prerequisites")
    return data


def word(address, value):
    return address, struct.pack("<i", value)


def monolith(oracle, data):
    vehicle = bytearray(52)
    struct.pack_into("<I", vehicle, 4, 0x100 if data["upgraded"] else 0)
    struct.pack_into("<h", vehicle, 10, 2)
    vehicle[14], vehicle[36] = 1, data["morale"]
    struct.pack_into("<h", vehicle, 46, 0 if data["home_base"] else -1)
    base = bytearray(308)
    base[48] = 2 if data["riot"] else 0
    base[140] = 4 if data["creche"] else 0
    base[144] = 8 if data["brood_pit"] else 0
    fixture = [
        (VEHICLES, bytes(vehicle)), (BASES, bytes(base)), (PROTOTYPES + 52 * 2 + 37, bytes([3])),
        (PROTOTYPES + 52 * 2 + 42, bytes([1])), (WEAPONS + 16 * 3 + 8, struct.pack("b", data["weapon_rating"])),
        word(0x96CC68 + FACTION_STRIDE, data["social_morale"]), word(0x946F28 + 0x59C, data["faction_morale"]),
        word(0x946F58 + 0x59C, 0x8000 if data["morale_immunity"] else 0),
    ]
    grade = oracle.execute(ALGORITHM, (0, 1, 0), fixture, function=MORALE,
                           dependencies=(FACILITY_BIT[1:],), allow_argument_writes=True)
    wants = oracle.execute(ALGORITHM, (0,), fixture, function=WANT_MONOLITH,
                           dependencies=(MORALE[1:], FACILITY_BIT[1:]))
    return {"effective_morale": grade, "wants_monolith": boolean_result(wants)}


def boolean_result(result):
    if result not in (0, 1):
        raise ProbeError("unexpected original predicate result")
    return bool(result)


def checkpoint(oracle, function, entry, stops, fixture, registers, locals_, *, mutable=(), dependencies=(), thread=None):
    """Read the reached boundary without executing the call, retry or continuation."""
    stack = bytearray(1024)
    start = FRAME - 768
    for offset, value in locals_.items():
        struct.pack_into("<i", stack, FRAME - start + offset, value)
    machine = Blocks(oracle.image, [function[1:], *dependencies], [*fixture, (start, stack)],
                     [*mutable, (start, start + len(stack))])
    for name, value in (registers | {"EBP": FRAME, "ESP": FRAME - 256}).items():
        machine.cpu.reg_write(getattr(machine.registers, "UC_X86_REG_" + name), value)
    if thread is not None:
        # Only the CRT's Windows thread-data accessor has an environmental
        # substitute. rand() runs its original instructions on the supplied TLS.
        def thread_data(cpu, *_):
            esp = machine.reg("esp")
            if machine.i32(esp) != 0x646022:
                raise ProbeError("unexpected caller of the thread-data service")
            cpu.reg_write(machine.registers.UC_X86_REG_EAX, thread)
            cpu.reg_write(machine.registers.UC_X86_REG_ESP, esp + 4)
            cpu.reg_write(machine.registers.UC_X86_REG_EIP, 0x646022)
        machine.cpu.hook_add(machine.uc.UC_HOOK_CODE, thread_data, begin=GETPTD, end=GETPTD)
    for address in stops:
        machine.cpu.hook_add(machine.uc.UC_HOOK_CODE, lambda cpu, *_: cpu.emu_stop(), begin=address, end=address)
    try:
        machine.cpu.emu_start(entry, 0, timeout=1_000_000, count=20000)
    except machine.uc.UcError as error:
        raise ProbeError(f"{function[0]} failed at {machine.reg('eip'):#x}: {error}") from error
    if machine.failure or machine.reg("eip") not in stops:
        raise ProbeError(machine.failure or "original did not reach a declared boundary")
    return stops[machine.reg("eip")], machine


def artifact_pod(oracle, data):
    owner = data["owner"]
    faction = owner * FACTION_STRIDE
    history = 0x96EA24 + faction
    bases = data["bases"]
    fixture = [
        word(0x9A649C, 0x40000 if data["no_artifacts"] else 0),
        word(0x9A64C0, 0x40000 if data["artifact_objective"] else 0), word(0x9A64CC, len(bases)),
        word(0x96DA3C + faction, sum(b[0] == owner for b in bases)),
        (0x96D23F + faction, bytes([data["active_artifacts"]])), word(0x93F660, 0),
        word(history, data["pod_awards"]), (VEHICLES + 10, struct.pack("<h", 7 if data["artifact_explorer"] else 2)),
        (PROTOTYPES + 52 * 7 + 42, bytes([12])), (PROTOTYPES + 52 * 2 + 42, bytes([1])),
    ]
    for index, (base_owner, linked) in enumerate(bases):
        record = bytearray(308)
        record[4] = base_owner
        struct.pack_into("<i", record, 48, 0x400 if linked else 0)
        fixture.append((BASES + index * 308, record))
    route, machine = checkpoint(
        oracle, POD, 0x57ABC7, {0x57A8D2: "reroll", 0x57B980: "spawn_call"},
        fixture, {"EDI": 5}, {-4: 2, -8: owner, -12: 4, -16: int(data["ocean"]), -24: 0, -40: 0},
        mutable=[(history, history + 4)])
    spawn = None
    if route == "spawn_call":
        spawn = list(struct.unpack("<4i", machine.read(machine.reg("esp"), 16)))
    return {"route": route, "spawn_arguments": spawn, "pod_awards_after": machine.i32(history)}


def artifact_base(oracle, data):
    index = data["base"]
    addr = BASES + 308 * index
    record = bytearray(308)
    record[4] = data["owner"]
    struct.pack_into("<i", record, 48, 0x400 if data["linked"] else 0)
    record[141] = int(data["network_node"])
    for off, value in ((64, data["minerals"]), (68, -1), (80, data["production_id"]), (156, 0)):
        struct.pack_into("<i", record, off, value)
    fixture = [
        (addr, record), (VEHICLES + 10, struct.pack("<h", 7)),
        (PROTOTYPES + 7 * 52 + 41, bytes([data["unit_cost_rows"]])),
        word(0x9A6564, data["translator_base"]), (0x9A64E8, bytes([1 << data["owner"] if data["human"] else 0])),
    ]
    route, machine = checkpoint(
        oracle, LINK, LINK[1], {0x56D03E: "study_call", 0x56D0CA: "consume_call", 0x56D0DE: "continue"},
        fixture, {"EBX": 0, "EDI": 0}, {-0x5C: index, -0x68: 1 << data["owner"], 8: 0},
        mutable=((addr + 64, addr + 72), (addr + 156, addr + 160)),
        dependencies=(FACILITY[1:], FACILITY_BIT[1:]))
    return {"route": route, "minerals": machine.i32(addr + 64), "previous_item": machine.i32(addr + 68),
            "mineral_snapshot": machine.i32(addr + 156),
            "call_vehicle": None if route == "continue" else machine.i32(machine.reg("esp"))}


def artifact_leap(oracle, data):
    # IDs 4 and 5 are intermediate techs with disjoint prerequisite pairs.
    rows = [{"id": i, "prerequisites": [-1, -1], "owners": 2 if data["ancestor_owners"] & (1 << i) else 0}
            for i in range(4)]
    for tech, pair in ((4, [0, 1]), (5, [2, 3]), (12, data["prerequisites"])):
        rows.append({"id": tech, "prerequisites": pair, "owners": 0})
    weapons = bytearray(16 * 26)
    for i in range(26):
        struct.pack_into("<h", weapons, i * 16 + 12, -2)
    available = data["available_weapon"]
    struct.pack_into("<bBBBh", weapons, available * 16 + 8, 2, 0, 0, 1, -1)
    candidate = (available + 1) % 26
    struct.pack_into("<bBBBh", weapons, candidate * 16 + 8, data["weapon_rating"], 0, 0, 1,
                     12 if data["weapon_unlock"] else -2)
    fixture = [*OriginalOracle.technology_fixture(rows), (WEAPONS, bytes(weapons)),
               word(0x96C9E4 + FACTION_STRIDE, data["faction_rank"])]
    for i in range(4):
        fixture.append((0x952800 + 12 * i, struct.pack("<h", 12 if i == 2 and data["reactor_unlock"] else -2)))
    result = oracle.execute(ALGORITHM, (12, 1), fixture, function=LEAP,
                            dependencies=(HAS_TECH[1:], WEAPON_BUDGET[1:]), instruction_limit=6000)
    return {"valid_tech_leap": boolean_result(result)}


def artifact_study(oracle, data):
    owner = data["owner"]
    flags_addr = 0x96C9E0 + owner * FACTION_STRIDE
    rows = []
    for index, (tech, pair) in enumerate(((0, [-1, -1]), (1, [-1, -1]), (2, [0, -1]),
                                          (12, [0, 1]), (39, [2, 12]), (80, [1, -1]))):
        enabled = index < 2 or data["enabled"] & (1 << (index - 2))
        rows.append({"id": tech, "prerequisites": pair if enabled else [-2, -2],
                     "owners": (1 << owner) if data["ownership"] & (1 << index) else 0})
    fixture = [*OriginalOracle.technology_fixture(rows), word(flags_addr, data["player_flags"]),
               word(0x9A6488, data["expansion"]), (THREAD + 20, struct.pack("<I", data["seed"]))]
    mutable = [(flags_addr, flags_addr + 4), (THREAD + 20, THREAD + 24)]
    base = data["base"]
    base_flags = BASES + base * 308 + 48
    if base >= 0:
        fixture.append(word(base_flags, 0x400 if data["linked"] else 0))
        mutable.append((base_flags, base_flags + 4))
    route, machine = checkpoint(
        oracle, STUDY, STUDY[1], {0x57D1D4: "award_call", 0x57D1DC: "no_award"}, fixture,
        {"ESI": base & 0xFFFFFFFF, "EBX": owner}, {}, mutable=mutable,
        dependencies=(HAS_TECH[1:], TECH_AVAIL[1:], RAND[1:], (GETPTD, GETPTD + 1)), thread=THREAD)
    award = list(struct.unpack("<4i", machine.read(machine.reg("esp"), 16))) if route == "award_call" else None
    return {"award_arguments": award, "player_flags": machine.i32(flags_addr),
            "base_flags": machine.i32(base_flags) if base >= 0 else None,
            "seed_after": struct.unpack("<I", machine.read(THREAD + 20, 4))[0]}


def observe(oracle, data):
    operations = {"monolith": monolith, "artifact_pod": artifact_pod,
                  "artifact_base": artifact_base, "artifact_leap": artifact_leap, "artifact_study": artifact_study}
    return operations[data["query"]](oracle, data)


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
