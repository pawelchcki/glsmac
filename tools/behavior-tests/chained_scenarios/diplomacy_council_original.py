"""One persistent original world for a bilateral dispute, Council agenda and probe quotes."""

import struct

from base_lifecycle.runtime import FACTION_STRIDE, FRAME, run
from diplomacy_deep import council_original as council
from diplomacy_deep.treaty_original import AMBIENCE, ENTRY, FIELDS
from diplomacy_probe import atrocity_original as atrocity
from diplomacy_probe import council_original as election
from diplomacy_probe import friction_original as friction
from diplomacy_probe import morale_original as probe
from diplomacy_probe.pricing_original import FUNCTION as MIND_CONTROL
from original import TECH_OWNERS, TECH_STRIDE, TECH_TABLE, _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import ProbeError


ALGORITHM = "chained_scenarios.diplomacy_council.v1"
ACTOR, VICTIM = 1, 2
TARGET_BASE = 1
TREATIES = {"remove_treaty": ("treaty_off", 2), "add_treaty": ("treaty_on", 2),
            "add_pact": ("treaty_on", 1)}
EVENTS = ("ordinary", "major")
PROPOSALS = (2, 8, 9)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported diplomacy chain")
    v = case["input"]
    _fields(v, {"treaty", "event", "prior_atrocities", "charter_repeals", "friction_delta",
                "proposal", "target_population", "probe_tech"})
    for key, choices in (("treaty", TREATIES), ("event", EVENTS)):
        if not isinstance(v[key], str) or v[key] not in choices:
            raise ProtocolError(f"unknown {key}")
    for key, low, high in (("prior_atrocities", 0, 30), ("charter_repeals", 0, 1),
                           ("friction_delta", -20, 20), ("proposal", 2, 9),
                           ("target_population", 1, 32)):
        _integer(v[key], low, high, key)
    if v["proposal"] not in PROPOSALS or type(v["probe_tech"]) is not bool:
        raise ProtocolError("invalid proposal or probe technology")
    return v


def relation(address, owner, other):
    return address + owner * FACTION_STRIDE + 4 * other


def initialize(rt):
    # Three dialog input/output services for the Council agenda; all game queries call the PE.
    council.initialize(rt)

    def notice(_this, args):
        # The major-atrocity loop ignores this presentation service's return value.
        stack = rt._emu.reg_read(rt._regs.UC_X86_REG_ESP)
        if rt.read_int(stack) != 0x55F733:
            raise ProbeError("unexpected notice caller")
        key, separator, _ = rt.read(args[1], 40).partition(b"\0")
        if not separator:
            raise ProbeError("unterminated notice key")
        rt.atrocity_notices.append(key.decode("ascii"))
        return 0

    rt.add_stub(0x48C0A0, notice, argument_count=5, callee_pops=False)
    for address, value in (
        (0x9BB568, 1), (0x9A6490, 0), (0x7FE06C, 0), (0x93F660, 0), (AMBIENCE, 0),
        (0x94988C, 0), (0x9A64C8, 1), (0x9A64C0, 0), (0x9A649C, 8),
        (0x9497CC, 20), (0x96CDDC + VICTIM * FACTION_STRIDE, -9999),
        (friction.CACHE_OWNER, VICTIM), (friction.CACHE_PARTNER, ACTOR),
        (friction.CACHE, 8), (relation(friction.FRICTION, VICTIM, ACTOR), 8),
        (relation(FIELDS["status"], ACTOR, VICTIM), 10),
        (relation(FIELDS["status"], VICTIM, ACTOR), 10),
        (0x96C9E8 + ACTOR * FACTION_STRIDE, 3), (0x96C9E8 + VICTIM * FACTION_STRIDE, 3),
        (0x96CAA0 + ACTOR * FACTION_STRIDE, 31), (0x9BB598, -1), (0x9A6800, 0),
        (0x96CC00 + VICTIM * FACTION_STRIDE, 500), (0x96EA60 + VICTIM * FACTION_STRIDE, 180),
        (probe.SOCIAL_PROBE + ACTOR * FACTION_STRIDE, 1),
    ):
        rt.write_int(address, value)
    for slot in council.SLOTS:
        offset = atrocity.FACTION_RULE_STRIDE * slot
        rt.write_int(election.FACTION_RULE_FLAGS + offset, 128 if slot == ACTOR else 0)
        rt.write_int(election.FACTION_RULE_FLAGS + offset + 4, 0)
        rt.write_int(0x946A50 + offset, 0)
        rt.write(0x946A84 + offset, b"B\0\0\0")
        rt.write(0x946A9C + offset, b"A\0\0\0")
    for proposal in council.PROPOSALS:
        rt.write_int(0x9A6830 + 12 * proposal, -1 if proposal < 10 else -2)
        rt.write_int(0x9A6618 + 4 * proposal, 0)
        rt.write_int(0x9A6644 + 4 * proposal, -9999)
    # Probe unit in actor's base at (0,0), a single-vehicle stack, prototype 1.
    vehicle = bytearray(52)
    struct.pack_into("<h", vehicle, 10, 1)
    vehicle[14], vehicle[36] = ACTOR, 2
    struct.pack_into("<hh", vehicle, 48, -1, -1)
    rt.write(0x952828, bytes(vehicle))
    rt.write(0x9AB892 + 52, bytes([probe.PROBE_PLAN]))
    rt.write(TECH_TABLE + 10 * TECH_STRIDE, bytes([2]))


def setup(rt, v):
    populations = [7, v["target_population"], 5, 6, 3, 4, 1]
    council.set_world(rt, {"caller": VICTIM, "turn": 100, "governor": -1,
                           "populations": populations})
    for i in range(7):
        rt.write_int(council.TILE_BUFFER + 44 * i + 8, 3 if i == 0 else 1)
    rt.write_int(0x96CBB4 + ACTOR * FACTION_STRIDE, v["prior_atrocities"])
    rt.write_int(0x9A6638, v["charter_repeals"])
    rt.write(TECH_OWNERS + 10, bytes([1 << ACTOR if v["probe_tech"] else 0]))
    rt.atrocity_notices = []
    rt.agenda_ids = []
    rt.requested = v["proposal"]


def read_relation(rt, field, owner, other):
    address = relation(FIELDS[field], owner, other)
    return int.from_bytes(rt.read(address, 4), "little", signed=field in ("combat", "spoke"))


def relations(rt):
    return {field: [read_relation(rt, field, owner, other)
                    for owner, other in ((ACTOR, VICTIM), (VICTIM, ACTOR))]
            for field in FIELDS}


def quote(rt):
    return council.signed(rt.cdecl(MIND_CONTROL[1], TARGET_BASE, ACTOR, 0))


def observe(rt, v):
    setup(rt, v)
    steps = []
    steps.append({"step": "opening_quote", "credits": quote(rt)})
    operation, mask = TREATIES[v["treaty"]]
    rt.cdecl(ENTRY[operation], ACTOR, VICTIM, mask)
    steps.append({"step": "treaty", **relations(rt), "ambience": rt.read_int(AMBIENCE)})
    steps.append({"step": "treaty_quote", "credits": quote(rt)})
    if v["event"] == "ordinary":
        rt.cdecl(atrocity.ATROCITY[1], ACTOR, VICTIM, 1, 1)
    else:
        rt.cdecl(atrocity.MAJOR[1], ACTOR, VICTIM)
    fields = {"atrocities": 0x96CBB4, "major_atrocities": 0x96CBB8,
              "blemishes": atrocity.BLEMISHES, "sanctions": 0x96CAA0}
    steps.append({"step": "atrocity", **relations(rt),
                  **{k: rt.read_int(a + ACTOR * FACTION_STRIDE) for k, a in fields.items()},
                  "victim_flags": rt.read_int(0x96C9E0 + VICTIM * FACTION_STRIDE),
                  "notice_turns": rt.read_int(0x9BB598), "notices": list(rt.atrocity_notices),
                  "status_to_actor": [read_relation(rt, "status", i, ACTOR) for i in council.SLOTS],
                  "status_from_actor": [read_relation(rt, "status", ACTOR, i) for i in council.SLOTS],
                  "agenda_to_actor": [read_relation(rt, "agenda", i, ACTOR) for i in council.SLOTS]})
    rt.cdecl(friction.CAUSE[1], VICTIM, ACTOR, v["friction_delta"])
    cache = rt.read_int(friction.CACHE)
    steps.append({"step": "friction", "stored": rt.read_int(relation(friction.FRICTION, VICTIM, ACTOR)),
                  "cached": cache})
    steps.append({"step": "mood", "value": council.signed(rt.cdecl(friction.MOOD[1], cache))})
    for owner, partner in ((VICTIM, ACTOR), (ACTOR, VICTIM)):
        steps.append({"step": "patience", "owner": owner,
                      "value": council.signed(rt.cdecl(friction.PATIENCE[1], partner, owner))})
    for slot in council.SLOTS:
        steps.append({"step": "vote_weight", "faction": slot,
                      "votes": council.signed(rt.cdecl(election.VOTES[1], slot))})
        steps.append({"step": "election_eligibility", "faction": slot,
                      "eligible": rt.cdecl(election.ELIGIBLE[1], slot)})
        steps.append({"step": "governor_preference", "faction": slot,
                      "score": council.signed(rt.cdecl(council.WANTS_PROP, slot, 0, VICTIM))})
    # Caller frame for the already-convened human proposal menu. No game fields are reset.
    for offset, value in ((8, VICTIM), (-0x1C, VICTIM), (-0x18, 1 << VICTIM),
                          (-0x14, 0), (-0x30, 0)):
        rt.write_int(FRAME + offset, value)
    stop = rt.segment(council.AGENDA_LOOP, list(council.AGENDA_STOPS),
                      registers={"EBX": VICTIM, "EDI": 0})
    steps.append({"step": "proposal", "listed": list(rt.agenda_ids),
                  "decision": council.AGENDA_STOPS[stop]})
    steps.append({"step": "probe_morale", "effective": rt.cdecl(probe.MORALE[1], 0, 1, 0),
                  "stored": rt.read(0x95284C, 1)[0]})
    steps.append({"step": "mind_control", "credits": quote(rt), **relations(rt)})
    return {"checkpoints": steps}


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize))
