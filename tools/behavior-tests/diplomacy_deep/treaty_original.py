"""Measure treaty transitions, surrender, contact and third-party intervention."""

import struct

from base_lifecycle.capture_original import CRT_THREAD, FIXTURES, dialog_stack, stack_service
from base_lifecycle.runtime import FRAME, run as run_adapter
from original import FACTION_STRIDE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE, _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import RETURN_ADDRESS


ALGORITHM = "diplomacy.bilateral_treaty_transitions.v1"
ENTRY = {
    "treaty_on": 0x55B870, "treaty_off": 0x55B760,
    "agenda_on": 0x55BA80, "agenda_off": 0x55B820, "pledge_truce": 0x53D160,
}
FIELDS = {"status": 0x96C9F8, "agenda": 0x96CA18, "combat": 0x96CB8C, "spoke": 0x96CA58}
AMBIENCE = 0x74DA9C
REPUTATION = 0x96CB08


WANTS_TO_SPEAK = 0x53DCE0
# Two species-specific exits and the cached decision are sampled at the return instruction.
# The shared decision checkpoint precedes the optional full diplomatic introduction.
CONTACT_STOPS = {0x53DE2A: "language_refusal", 0x53DEA7: "language_refusal",
         0x53DF10: "cached_return", 0x53E22A: "invitation_dispatch"}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported bilateral treaty contract")
    v = case["input"]
    if isinstance(v, dict) and v.get("mode") == "contact":
        return validate_contact(v)
    if isinstance(v, dict) and v.get("mode") == "escalation":
        _fields(v, {"mode", "hostility", "refused", "last_spoke", "player_status", "rival_status"})
        _integer(v["hostility"], 0, 4, "hostility")
        if type(v["refused"]) is not bool:
            raise ProtocolError("refused must be boolean")
        _integer(v["last_spoke"], -1, 1000, "last_spoke")
        for key in ("player_status", "rival_status"):
            _integer(v[key], 0, 0xFFFFFFFF, key)
        return v
    if isinstance(v, dict) and v.get("mode") == "intervention":
        _fields(v, {"mode", "defender", "attacker", "current", "humans", "alive",
                    "to_defender", "to_attacker"})
        for key in ("defender", "attacker", "current"):
            _integer(v[key], 1, 7, key)
        if v["defender"] == v["attacker"]:
            raise ProtocolError("attacker and defender must differ")
        for key in ("humans", "alive"):
            _integer(v[key], 0, 254, key)
            if v[key] & 1:
                raise ProtocolError("expected playable faction bits")
        for key in ("to_defender", "to_attacker"):
            if not isinstance(v[key], list) or len(v[key]) != 7:
                raise ProtocolError("expected seven directed status words")
            for value in v[key]:
                _integer(value, 0, 0xFFFFFFFF, key)
        return v
    if isinstance(v, dict) and v.get("mode") == "surrender":
        _fields(v, {"mode", "turn", "bases", "might", "military", "rival_rank",
                    "rival_status", "rival_agenda", "allies"})
        for key, low, high in (("turn", 1, 1000), ("bases", 0, 100), ("rival_rank", 0, 7),
                               ("rival_status", 0, 0xFFFFFFFF), ("rival_agenda", 0, 0xFFFFFFFF),
                               ("allies", 0, 2)):
            _integer(v[key], low, high, key)
        for key in ("might", "military"):
            if not isinstance(v[key], list) or len(v[key]) != 2:
                raise ProtocolError(f"{key} requires two faction values")
            for value in v[key]:
                _integer(value, 0, 1000, key)
        return v
    if isinstance(v, dict) and v.get("mode") == "unmet_commlink":
        _fields(v, {"mode", "first", "second", "alive"})
        for key in ("first", "second"):
            _integer(v[key], 1, 7, key)
        if v["first"] == v["second"] or type(v["alive"]) is not bool:
            raise ProtocolError("unmet commlink requires distinct parties and boolean alive")
        return v
    _fields(v, {"first", "second", "current", "turn", "ambience", "initial", "steps"})
    for key in ("first", "second", "current"):
        _integer(v[key], 1, 7, key)
    if v["first"] == v["second"]:
        raise ProtocolError("the treaty requires two distinct parties")
    _integer(v["turn"], 1, 1000, "turn")
    _integer(v["ambience"], 0, 0xFFFFFFFF, "ambience")
    if not isinstance(v["initial"], list) or len(v["initial"]) != 2:
        raise ProtocolError("expected two initial directed records")
    for row in v["initial"]:
        _fields(row, {*FIELDS, "reputation"})
        for key in ("status", "agenda"):
            _integer(row[key], 0, 0xFFFFFFFF, key)
        _integer(row["combat"], -10000, 10000, "combat")
        _integer(row["spoke"], -1, 1000, "spoke")
        _integer(row["reputation"], -100, 100, "reputation")
    if not isinstance(v["steps"], list) or not 1 <= len(v["steps"]) <= 5:
        raise ProtocolError("expected one to five steps")
    for action in v["steps"]:
        _fields(action, {"operation", "reverse"}, {"mask"})
        op = action["operation"]
        if not isinstance(op, str) or op not in ENTRY or type(action["reverse"]) is not bool:
            raise ProtocolError("unrecognized operation or direction")
        if op == "pledge_truce":
            if "mask" in action:
                raise ProtocolError("silent truce has no mask argument")
        else:
            _integer(action.get("mask"), 0, 0xFFFFFFFF, "mask")
    return v


def put(runtime, address, word):
    runtime.write(address, struct.pack("<I", word & 0xFFFFFFFF))


def get(runtime, address, signed=False):
    return int.from_bytes(runtime.read(address, 4), "little", signed=signed)


def surrender(runtime, v):
    # Partial negotiation evaluation. Slot 1 is human and ranks first by might.
    # Scenario aggregate base counts are independent of the empty spatial fixture.
    for address, value in ((0x9A64C8, 0), (0x9A64CC, 0), (0x9A64D4, v["turn"]),
                           (0x9A6508, 1), (0x9A6504, 2), (0x9A649C, 0),
                           (0x96C9E8 + FACTION_STRIDE, 5), (0x96DA3C + FACTION_STRIDE, v["bases"]),
                           (0x96C9E4 + FACTION_STRIDE, 7), (0x96C9E4 + 2 * FACTION_STRIDE, v["rival_rank"]),
                           (FIELDS["status"] + 2 * FACTION_STRIDE + 4, v["rival_status"]),
                           (FIELDS["agenda"] + 2 * FACTION_STRIDE + 4, v["rival_agenda"])):
        put(runtime, address, value)
    runtime.write(0x9A64E8, bytes([2, 0x1E]))
    for slot in (1, 2):
        put(runtime, 0x945DD8 + 4 * slot, v["might"][slot - 1])
        put(runtime, 0x96DA40 + slot * FACTION_STRIDE, v["military"][slot - 1])
    for slot in range(3, 3 + v["allies"]):
        put(runtime, FIELDS["status"] + 2 * FACTION_STRIDE + 4 * slot, 3)
        put(runtime, 0x945DD8 + 4 * slot, 5)
    runtime.cdecl(0x53A980, 1, 2, 0)
    return {key: get(runtime, address, True) for key, address in (
        ("can_surrender", 0x93FA24), ("hostility", 0x93FA60), ("previous_hostility", 0x93FA68),
        ("rival_pacts", 0x93F7E0), ("rival_pact_score", 0x93F7F8), ("tribute_demand", 0x93FA88),
        ("friction", 0x93FA74),
    )}


def validate_contact(v):
    _fields(v, {"mode", "first", "second", "alien_mask", "social_psych_owners",
                "progenitor_psych_owners", "caption_off", "initial_mode", "button"})
    for key in ("first", "second"):
        _integer(v[key], 1, 7, key)
    if v["first"] == v["second"]:
        raise ProtocolError("contact requires two distinct factions")
    for key in ("alien_mask", "social_psych_owners", "progenitor_psych_owners"):
        _integer(v[key], 0, 254, key)
        if v[key] & 1:
            raise ProtocolError(f"{key} must name playable slots")
    for key in ("initial_mode", "button"):
        _integer(v[key], 0, 1, key)
    if type(v["caption_off"]) is not bool:
        raise ProtocolError("caption_off must be a boolean")
    return v


def initialize(rt):
    dialog_stack(rt)
    stack_service(rt, 0x6491C3, 0, False, CRT_THREAD)
    stack_service(rt, 0x5FD370, 0, False, 0)
    # Headless equivalents for the announcement window, popup layout and portrait drawing.
    for address, arguments in ((0x458F10, 2), (0x406380, 6), (0x6108E0, 3)):
        stack_service(rt, address, arguments, True, 0)

    def choose(_this, _args):
        rt.contact_buttons.append(rt.contact_button)
        return rt.contact_button

    rt.add_stub(0x602600, choose, argument_count=2, callee_pops=True)


def observe_contact(rt, v):
    first, second = v["first"], v["second"]
    for address, value in (
        (0x939284, first), (0x9A64D4, 20), (0x9A6488, 1), (0x689370, -1), (0x9BBFF8, 0),
        (0x7F685C, FIXTURES + 0x80), (0x9B90F8, FIXTURES + 0x4000),
        (0x9B90DC, FIXTURES + 0x3000), (0x9B90E4, 0x100), (0x93F660, 0), (0x9A64CC, 0),
        (0x9A64C8, 0), (0x68D43C, -1), (0x68D440, -1), (0x9BB568, 1),
        (0x93FAC8, int(v["caption_off"])), (0x93FACC, v["initial_mode"]),
    ):
        rt.write_int(address, value)
    rt.write(0x9A64E8, bytes([1 << first, (1 << first) | (1 << second)]))
    for slot in (first, second):
        rt.write_int(0x946F58 + 0x59C * slot, 128 if v["alien_mask"] & (1 << slot) else 0)
    for tech, field in ((4, "social_psych_owners"), (78, "progenitor_psych_owners")):
        rt.write(TECH_TABLE + TECH_STRIDE * tech + 36, struct.pack("<ii", -1, -1))
        rt.write(TECH_OWNERS + tech, bytes([v[field]]))
    rt.contact_buttons = []
    rt.contact_button = v["button"]
    caller_stack = FRAME - 64
    rt.write(caller_stack, struct.pack("<III", RETURN_ADDRESS, first, second))
    stop = rt.segment(WANTS_TO_SPEAK, tuple(CONTACT_STOPS), registers={"ESP": caller_stack})
    return {"checkpoint": CONTACT_STOPS[stop], "caption_off": rt.read_int(0x93FAC8),
            "caption_mode": rt.read_int(0x93FACC), "contact_target": rt.read_int(0x93F7CC),
            "buttons_used": rt.contact_buttons,
            "return_value": (None if stop == 0x53E22A else rt._emu.reg_read(rt._regs.UC_X86_REG_EAX))}


def unmet_commlink(runtime, v):
    if not hasattr(runtime, "commlink_messages"):
        runtime.commlink_messages = []

        def notice(_this, args):
            key = runtime.read(args[0], 32).split(b"\0", 1)[0].decode("ascii")
            runtime.commlink_messages.append({"key": key, "duration_ms": args[1]})
            return 0

        runtime.add_stub(0x47A890, notice, argument_count=4, callee_pops=True)
    runtime.commlink_messages.clear()
    first, second = v["first"], v["second"]
    runtime.write(0x9A64E9, bytes([(1 << first) | (int(v["alive"]) << second)]))
    result = runtime.cdecl(0x5589E0, first, second | 0x10)
    return {"returned": result, "selected_target_word": get(runtime, 0x93F7CC),
            "notices": list(runtime.commlink_messages)}


def intervention(runtime, v):
    if not hasattr(runtime, "defense_dialogs"):
        runtime.defense_dialogs = []

        def popup(_this, args):
            key = runtime.read(args[0], 24).split(b"\0", 1)[0].decode("ascii")
            ally = runtime.read(0x9BB5E8, 24).split(b"\0", 1)[0].decode("ascii")
            runtime.defense_dialogs.append({"key": key, "ally": ally})
            return 0

        runtime.add_stub(0x5BF310, popup, argument_count=2, callee_pops=False)
    runtime.defense_dialogs.clear()
    defender, attacker = v["defender"], v["attacker"]
    word_tables = {"status": FIELDS["status"], "spoke": FIELDS["spoke"],
                   "counter": 0x96CA78, "combat": FIELDS["combat"]}

    def snapshot():
        return {key: [struct.unpack("<8I", runtime.read(base + i * FACTION_STRIDE, 32))
                      for i in range(1, 8)] for key, base in word_tables.items()}

    for address, value in ((0x939284, v["current"]), (0x9A64D4, 137), (0x9A6490, 0), (0x7FE06C, 0)):
        put(runtime, address, value)
    runtime.write(0x9A64E8, bytes((v["humans"], v["alive"])))
    for slot in range(1, 8):
        offset = slot * FACTION_STRIDE
        put(runtime, FIELDS["status"] + offset + 4 * defender, v["to_defender"][slot - 1])
        put(runtime, FIELDS["status"] + offset + 4 * attacker, v["to_attacker"][slot - 1])
        runtime.write(FIELDS["combat"] + offset, struct.pack("<8I", *range(8)))
        runtime.write(0x946D34 + slot * 0x59C, f"Faction{slot}".encode("ascii") + b"\0")
    before = snapshot()
    runtime.cdecl(0x50BA50, defender, attacker)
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
    for address, value in ((0x93FA60, v["hostility"]), (FRAME - 0x38, int(v["refused"])),
                           (0x93F7E4, v["last_spoke"]), (0x93FAC8, 1), (0x93FACC, 1),
                           (0x939284, 1), (0x93F660, 0), (0x9A64D4, 100), (0x9A6490, 0),
                           (0x7FE06C, 0), (0x9A64CC, 0), (0x9A64C8, 0)):
        put(runtime, address, value)
    runtime.write(0x9A64E8, bytes([2, 6]))
    pair = ((1, 2), (2, 1))
    for (a, b), key in zip(pair, ("player_status", "rival_status"), strict=True):
        put(runtime, FIELDS["status"] + a * FACTION_STRIDE + 4 * b, v[key])
        put(runtime, FIELDS["combat"] + a * FACTION_STRIDE + 4 * b, a * 3)
    stops = {0x5558DF: "vendetta_set", 0x550522: "continue", 0x550529: "continue_at_spoke_check"}
    pc = runtime.segment(0x55586D, tuple(stops), registers={"EDI": 1, "ESI": 2})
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
    put(runtime, 0x939284, v["current"])
    put(runtime, 0x9A64D4, v["turn"])
    put(runtime, AMBIENCE, v["ambience"])
    # Audio disabled, diplomacy window hidden, offline, zero bases and vehicles.
    for address in (0x9A6490, 0x7FE06C, 0x93F660, 0x9A64CC, 0x9A64C8):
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


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, validate_case, observe, initialize))
