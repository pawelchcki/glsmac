"""Observe a bilateral dispute, Council agenda and probe quotes in one Classic PE world."""

import struct

from base_lifecycle.runtime import FRAME
from chained_scenarios import diplomacy_council_original as contract
from chained_scenarios.diplomacy_council_original import (
    ACTOR, ALGORITHM, TARGET_BASE, TREATIES, VICTIM, validate_case,
)
from classic_smac import combat as units, core
from classic_smac.combat import FACTION_RULE_STRIDE, FACTION_STRIDE, PROTOTYPES, VEHICLES
from classic_smac.core import TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from classic_smac_chained.runtime import run
from classic_smac_deep import diplomacy_atrocity as atrocity
from classic_smac_deep import diplomacy_morale as probe
from classic_smac_deep import diplomacy_pricing as pricing
from classic_smac_deep import diplomacy_relations as friction
from classic_smac_events import diplomacy_council as council
from classic_smac_events import diplomacy_treaty as treaty
from classic_smac_events.diplomacy_treaty import AMBIENCE, ENTRY, FIELDS
from unicorn_runtime import ProbeError


def relation(address, owner, other):
    return address + owner * FACTION_STRIDE + 4 * other


def initialize(rt):
    # Three dialog input/output services for the Council agenda; all game queries call the PE.
    council.initialize(rt)

    def record_notice(key_address, caller):
        stack = rt._emu.reg_read(rt._regs.UC_X86_REG_ESP)
        if rt.read_int(stack) != caller:
            raise ProbeError("unexpected atrocity notice caller")
        key, separator, _ = rt.read(key_address, 40).partition(b"\0")
        if not separator:
            raise ProbeError("unterminated notice key")
        rt.atrocity_notices.append(key.decode("ascii"))
        return 0

    # Classic presents ordinary sanctions with a tip and major sanctions with a popup.
    rt.add_stub(0x4879D0, lambda _this, args: record_notice(args[0], 0x575886),
                argument_count=4, callee_pops=True)
    rt.add_stub(0x499B70, lambda _this, args: record_notice(args[1], 0x575BB3),
                argument_count=5, callee_pops=False)
    for address, value in (
        (0x9C3974, 1), (0x959F98, 0), (0x81AFEC, 0), (0x949308, 0), (AMBIENCE, 0),
        (0x9B8B14, 0), (0x959FD0, 1), (0x959FC8, 0), (0x959FA4, 8),
        (0x9BA4BC, 20), (0x95D5A4 + VICTIM * FACTION_STRIDE, -9999),
        (friction.CACHE_OWNER, VICTIM), (friction.CACHE_PARTNER, ACTOR),
        (friction.CACHE, 8), (relation(friction.FRICTION, VICTIM, ACTOR), 8),
        (relation(FIELDS["status"], ACTOR, VICTIM), 10),
        (relation(FIELDS["status"], VICTIM, ACTOR), 10),
        (0x95D1B0 + ACTOR * FACTION_STRIDE, 3), (0x95D1B0 + VICTIM * FACTION_STRIDE, 3),
        (0x95D268 + ACTOR * FACTION_STRIDE, 31), (0x9C39A4, -1), (0x95A28C, 0),
        (0x95D3C8 + VICTIM * FACTION_STRIDE, 500), (0x95F218 + VICTIM * FACTION_STRIDE, 180),
        (probe.SOCIAL_PROBE + ACTOR * FACTION_STRIDE, 1),
    ):
        rt.write_int(address, value)
    for slot in council.SLOTS:
        offset = FACTION_RULE_STRIDE * slot
        rt.write_int(friction.FACTION_RULE_FLAGS + offset, 0)
        rt.write_int(friction.FACTION_RULE_FLAGS + offset + 4, 0)
        rt.write_int(0x95A4C8 + offset, 0)
        rt.write(0x95A4FC + offset, b"B\0\0\0")
        rt.write(0x95A514 + offset, b"A\0\0\0")
    for proposal in range(11):
        rt.write_int(0x96E228 + 12 * proposal, -1 if proposal < 10 else -2)
        rt.write_int(0x95A0A4 + 4 * proposal, 0)
        rt.write_int(0x95A0D0 + 4 * proposal, -9999)
    # Probe unit in actor's base at (0,0), a single-vehicle stack, prototype 1.
    vehicle = bytearray(52)
    struct.pack_into("<h", vehicle, 10, 1)
    vehicle[14], vehicle[36] = ACTOR, 2
    struct.pack_into("<hh", vehicle, 48, -1, -1)
    rt.write(VEHICLES, bytes(vehicle))
    rt.write(PROTOTYPES + 42 + 52, bytes([probe.PROBE_PLAN]))
    rt.write(TECH_TABLE + 10 * TECH_STRIDE, bytes([2]))


def setup(rt, v):
    populations = [7, v["target_population"], 5, 6, 3, 4, 1]
    council.set_world(rt, {"caller": VICTIM, "turn": 100, "governor": -1,
                           "populations": populations})
    for i in range(7):
        rt.write_int(council.TILE_BUFFER + 44 * i + 8, 3 if i == 0 else 1)
    rt.write_int(0x95D37C + ACTOR * FACTION_STRIDE, v["prior_atrocities"])
    rt.write_int(0x95A0C4, v["charter_repeals"])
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
    return council.signed(rt.cdecl(pricing.FUNCTION[1], TARGET_BASE, ACTOR, 0))


def observe(rt, v):
    setup(rt, v)
    steps = []
    steps.append({"step": "opening_quote", "credits": quote(rt)})
    operation, mask = TREATIES[v["treaty"]]
    rt.cdecl(ENTRY[operation], ACTOR, VICTIM, mask)
    steps.append({"step": "treaty", **relations(rt), "ambience": rt.read_int(AMBIENCE)})
    steps.append({"step": "treaty_quote", "credits": quote(rt)})
    if v["event"] == "ordinary":
        rt.cdecl(atrocity.ORDINARY[1], ACTOR, VICTIM, 1)
    else:
        rt.cdecl(atrocity.MAJOR[1], ACTOR, VICTIM)
    fields = {"atrocities": 0x95D37C, "major_atrocities": 0x95D380,
              "blemishes": 0x95D2CC, "sanctions": 0x95D268}
    steps.append({"step": "atrocity", **relations(rt),
                  **{k: rt.read_int(a + ACTOR * FACTION_STRIDE) for k, a in fields.items()},
                  "victim_flags": rt.read_int(0x95D1A8 + VICTIM * FACTION_STRIDE),
                  "notice_turns": rt.read_int(0x9C39A4), "notices": list(rt.atrocity_notices),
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
                      "votes": council.signed(rt.cdecl(friction.VOTES[1], slot))})
        steps.append({"step": "election_eligibility", "faction": slot,
                      "eligible": rt.cdecl(friction.ELIGIBLE[1], slot)})
        steps.append({"step": "governor_preference", "faction": slot,
                      "score": council.signed(rt.cdecl(council.WANTS_PROP, slot, 0, VICTIM))})
    # Caller frame for the already-convened human proposal menu. No game fields are reset.
    stack = FRAME - 0x5500
    for offset, value in ((0x53C4, VICTIM), (0x1C, VICTIM), (0x18, 1 << VICTIM),
                          (0x28, 0), (0x2C, 0), (0x14, -1), (0x24, 0)):
        rt.write_int(stack + offset, value)
    stop = rt.segment(council.AGENDA_LOOP, list(council.AGENDA_STOPS),
                      registers={"ESP": stack, "EBX": VICTIM, "EDI": 0})
    steps.append({"step": "proposal", "listed": list(rt.agenda_ids),
                  "decision": council.AGENDA_STOPS[stop]})
    steps.append({"step": "probe_morale", "effective": rt.cdecl(probe.MORALE[1], 0, 1, 0),
                  "stored": rt.read(VEHICLES + 36, 1)[0]})
    steps.append({"step": "mind_control", "credits": quote(rt), **relations(rt)})
    return {"checkpoints": steps}


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize,
                         extra_sources=[m.__file__ for m in
                                        (contract, core, units, atrocity, council, friction, pricing, probe, treaty)]))
