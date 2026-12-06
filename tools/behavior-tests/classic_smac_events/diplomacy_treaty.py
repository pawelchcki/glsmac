"""Classic SMAC treaty fixture and observation boundaries."""

import struct

from base_lifecycle.capture_original import CRT_THREAD, FIXTURES, dialog_stack, stack_service
from base_lifecycle.runtime import FRAME
from classic_smac.core import FACTION_STRIDE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from unicorn_runtime import RETURN_ADDRESS


ALGORITHM = "diplomacy.bilateral_treaty_transitions.v1"
ENTRY = {
    "treaty_on": 0x572480, "treaty_off": 0x572350,
    "agenda_on": 0x5726A0, "agenda_off": 0x572420, "pledge_truce": 0x5522C0,
}
FIELDS = {"status": 0x95D1C0, "agenda": 0x95D1E0, "combat": 0x95D354, "spoke": 0x95D220}
AMBIENCE = 0x76BEE4
REPUTATION = 0x95D2D0


WANTS_TO_SPEAK = 0x552FD0
# The Classic contact controller can return its cached decision or dispatch the invitation.
CONTACT_STOPS = {0x553086: "cached_return", 0x5533A2: "invitation_dispatch"}


def put(runtime, address, word):
    runtime.write(address, struct.pack("<I", word & 0xFFFFFFFF))


def get(runtime, address, signed=False):
    return int.from_bytes(runtime.read(address, 4), "little", signed=signed)


def surrender(runtime, v):
    # Partial negotiation evaluation. Slot 1 is human and ranks first by might.
    # Scenario aggregate base counts are independent of the empty spatial fixture.
    for address, value in ((0x959FD0, 0), (0x959FD4, 0), (0x959FDC, v["turn"]),
                           (0x95A010, 1), (0x95A00C, 2), (0x959FA4, 0),
                           (0x95D1B0 + FACTION_STRIDE, 5), (0x95E200 + FACTION_STRIDE, v["bases"]),
                           (0x95D1AC + FACTION_STRIDE, 7), (0x95D1AC + 2 * FACTION_STRIDE, v["rival_rank"]),
                           (FIELDS["status"] + 2 * FACTION_STRIDE + 4, v["rival_status"]),
                           (FIELDS["agenda"] + 2 * FACTION_STRIDE + 4, v["rival_agenda"])):
        put(runtime, address, value)
    runtime.write(0x959FF0, bytes([2, 0x1E]))
    for slot in (1, 2):
        put(runtime, 0x94FA20 + 4 * slot, v["might"][slot - 1])
        put(runtime, 0x95E204 + slot * FACTION_STRIDE, v["military"][slot - 1])
    for slot in range(3, 3 + v["allies"]):
        put(runtime, FIELDS["status"] + 2 * FACTION_STRIDE + 4 * slot, 3)
        put(runtime, 0x94FA20 + 4 * slot, 5)
    runtime.cdecl(0x54FA20, 1, 2, 0)
    return {key: get(runtime, address, True) for key, address in (
        ("can_surrender", 0x949734), ("hostility", 0x949738), ("previous_hostility", 0x949708),
        ("rival_pacts", 0x9494DC), ("rival_pact_score", 0x9494D8), ("tribute_demand", 0x949750),
        ("friction", 0x949754),
    )}


def initialize(rt):
    dialog_stack(rt)
    stack_service(rt, 0x665681, 0, False, CRT_THREAD)
    stack_service(rt, 0x616490, 0, False, 0)
    # Headless equivalents for the announcement window, popup layout and portrait drawing.
    for address, arguments in ((0x465380, 2), (0x61AFA0, 6), (0x62AD10, 3)):
        stack_service(rt, address, arguments, True, 0)

    def choose(_this, _args):
        rt.contact_buttons.append(rt.contact_button)
        return rt.contact_button

    rt.add_stub(0x61B9D0, choose, argument_count=2, callee_pops=True)


def observe_contact(rt, v):
    first, second = v["first"], v["second"]
    for address, value in (
        (0x9430D4, first), (0x959FDC, 20), (0x6AAE18, -1), (0x9C4400, 0),
        (0x813774, FIXTURES + 0x80), (0x9C15B8, FIXTURES + 0x4000),
        (0x9C159C, FIXTURES + 0x3000), (0x9C15A4, 0x100), (0x949308, 0), (0x959FD4, 0),
        (0x959FD0, 0), (0x6AD928, -1), (0x6AD92C, -1), (0x9C3974, 1),
        (0x94976C, int(v["caption_off"])), (0x949770, v["initial_mode"]),
    ):
        rt.write_int(address, value)
    rt.write(0x959FF0, bytes([1 << first, (1 << first) | (1 << second)]))
    for tech, field in ((4, "social_psych_owners"), (78, "progenitor_psych_owners")):
        rt.write(TECH_TABLE + TECH_STRIDE * tech + 36, struct.pack("<ii", -1, -1))
        rt.write(TECH_OWNERS + tech, bytes([v[field]]))
    rt.contact_buttons = []
    rt.contact_button = v["button"]
    caller_stack = FRAME - 64
    rt.write(caller_stack, struct.pack("<III", RETURN_ADDRESS, first, second))
    stop = rt.segment(WANTS_TO_SPEAK, tuple(CONTACT_STOPS), registers={"ESP": caller_stack})
    return {"checkpoint": CONTACT_STOPS[stop], "caption_off": rt.read_int(0x94976C),
            "caption_mode": rt.read_int(0x949770), "contact_target": rt.read_int(0x949710),
            "buttons_used": rt.contact_buttons,
            "return_value": (None if stop == 0x5533A2 else rt._emu.reg_read(rt._regs.UC_X86_REG_EAX))}


def unmet_commlink(runtime, v):
    if not hasattr(runtime, "commlink_messages"):
        runtime.commlink_messages = []

        def notice(_this, args):
            key = runtime.read(args[0], 32).split(b"\0", 1)[0].decode("ascii")
            runtime.commlink_messages.append({"key": key, "duration_ms": args[1]})
            return 0

        runtime.add_stub(0x4879D0, notice, argument_count=4, callee_pops=True)
    runtime.commlink_messages.clear()
    first, second = v["first"], v["second"]
    runtime.write(0x959FF1, bytes([(1 << first) | (int(v["alive"]) << second)]))
    result = runtime.cdecl(0x56F5E0, first, second | 0x10)
    return {"returned": result, "selected_target_word": get(runtime, 0x949710),
            "notices": list(runtime.commlink_messages)}


def intervention(runtime, v):
    if not hasattr(runtime, "defense_dialogs"):
        runtime.defense_dialogs = []

        def popup(_this, args):
            key = runtime.read(args[0], 24).split(b"\0", 1)[0].decode("ascii")
            ally = runtime.read(0x9C39F4, 24).split(b"\0", 1)[0].decode("ascii")
            runtime.defense_dialogs.append({"key": key, "ally": ally})
            return 0

        runtime.add_stub(0x5D6330, popup, argument_count=2, callee_pops=False)
    runtime.defense_dialogs.clear()
    defender, attacker = v["defender"], v["attacker"]
    word_tables = {"status": FIELDS["status"], "spoke": FIELDS["spoke"],
                   "counter": 0x95D240, "combat": FIELDS["combat"]}

    def snapshot():
        return {key: [struct.unpack("<8I", runtime.read(base + i * FACTION_STRIDE, 32))
                      for i in range(1, 8)] for key, base in word_tables.items()}

    for address, value in ((0x9430D4, v["current"]), (0x959FDC, 137), (0x959F98, 0), (0x81AFEC, 0)):
        put(runtime, address, value)
    runtime.write(0x959FF0, bytes((v["humans"], v["alive"])))
    for slot in range(1, 8):
        offset = slot * FACTION_STRIDE
        put(runtime, FIELDS["status"] + offset + 4 * defender, v["to_defender"][slot - 1])
        put(runtime, FIELDS["status"] + offset + 4 * attacker, v["to_attacker"][slot - 1])
        runtime.write(FIELDS["combat"] + offset, struct.pack("<8I", *range(8)))
        runtime.write(0x95A7AC + slot * 0x59C, f"Faction{slot}".encode("ascii") + b"\0")
    before = snapshot()
    runtime.cdecl(0x51FCA0, defender, attacker)
    after = snapshot()
    changes = []
    for owner in range(1, 8):
        for target in range(8):
            row = {key: after[key][owner - 1][target] for key in word_tables
                   if before[key][owner - 1][target] != after[key][owner - 1][target]}
            if row:
                changes.append({"from": owner, "to": target, **row})
    return {"changes": changes, "dialogs": list(runtime.defense_dialogs)}


def escalation(runtime, v):
    # The refused-demand branch in communicate uses a cached earlier
    # negotiation checkpoint. Suppress the already handled speaker caption.
    for address, value in ((0x949738, v["hostility"]), (FRAME - 256 + 0x48, int(v["refused"])),
                           (0x9494C0, v["last_spoke"]), (0x94976C, 1), (0x949770, 1),
                           (0x9430D4, 1), (0x949308, 0), (0x959FDC, 100), (0x959F98, 0),
                           (0x81AFEC, 0), (0x959FD4, 0), (0x959FD0, 0)):
        put(runtime, address, value)
    runtime.write(0x959FF0, bytes([2, 6]))
    pair = ((1, 2), (2, 1))
    for (a, b), key in zip(pair, ("player_status", "rival_status"), strict=True):
        put(runtime, FIELDS["status"] + a * FACTION_STRIDE + 4 * b, v[key])
        put(runtime, FIELDS["combat"] + a * FACTION_STRIDE + 4 * b, a * 3)
    stops = {0x56C2D2: "vendetta_set", 0x566E41: "continue", 0x566E48: "continue_at_spoke_check"}
    pc = runtime.segment(0x56C25F, tuple(stops), registers={"EBX": 1, "EBP": 2})
    return {"branch": stops[pc], **{
        key: [get(runtime, FIELDS[key] + a * FACTION_STRIDE + 4 * b) for a, b in pair]
        for key in ("status", "combat")
    }}


def observe(runtime, v):
    if v.get("mode") == "contact":
        return observe_contact(runtime, v)
    if v.get("mode") == "escalation":
        return escalation(runtime, v)
    if v.get("mode") == "intervention":
        return intervention(runtime, v)
    if v.get("mode") == "surrender":
        return surrender(runtime, v)
    if v.get("mode") == "unmet_commlink":
        return unmet_commlink(runtime, v)
    first, second = v["first"], v["second"]
    parties = ((first, second), (second, first))
    put(runtime, 0x9430D4, v["current"])
    put(runtime, 0x959FDC, v["turn"])
    put(runtime, AMBIENCE, v["ambience"])
    # Audio disabled, diplomacy window hidden, offline, zero bases and vehicles.
    for address in (0x959F98, 0x81AFEC, 0x949308, 0x959FD4, 0x959FD0):
        put(runtime, address, 0)
    for (owner, rival), row in zip(parties, v["initial"], strict=True):
        for key, base in FIELDS.items():
            put(runtime, base + owner * FACTION_STRIDE + 4 * rival, row[key])
        put(runtime, REPUTATION + owner * FACTION_STRIDE, row["reputation"])

    checkpoints = []
    for action in v["steps"]:
        owner, rival = parties[int(action["reverse"])]
        runtime.cdecl(ENTRY[action["operation"]], owner, rival, action.get("mask", 0))
        data = {"ambience": get(runtime, AMBIENCE)}
        for key, base in FIELDS.items():
            data[key] = [get(runtime, base + a * FACTION_STRIDE + 4 * b, key in ("combat", "spoke"))
                         for a, b in parties]
        data["reputation"] = [get(runtime, REPUTATION + a * FACTION_STRIDE, True) for a, _ in parties]
        checkpoints.append(data)
    return {"checkpoints": checkpoints}
