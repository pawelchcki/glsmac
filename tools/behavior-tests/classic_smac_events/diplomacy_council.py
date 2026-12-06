"""Classic SMAC council fixture and observation boundaries."""

import struct

from base_lifecycle.runtime import FRAME
from diplomacy_deep.council_original import RELATIONS, SLOTS, signed
from classic_smac.tiles import BASE_TABLE as BASE, BASE_STRIDE, FACTION_STRIDE
from classic_smac.core import TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from unicorn_runtime import STACK_BASE

WANTS_PROP = 0x53FB20
GET_VOTE = 0x540AB0
AGENDA_LOOP = 0x541917
AGENDA_STOPS = {
    0x541D18: "empty_agenda", 0x541E93: "no_selection",
    0x541F85: "caller_cooldown", 0x5420F6: "proposal_cooldown", 0x54220B: "may_proceed",
}
BUY_VOTE_AFTER_SETUP = 0x553DC7
BUY_STOPS = {
    0x553E5F: "hostile_relations", 0x55429C: "vote_for_seller",
    0x554382: "refused", 0x5546D4: "terms",
}
TECH_OFFERS = (0x949730, 0x94972C, 0x949728, 0x949724)
TILE_BUFFER = STACK_BASE


def initialize(rt):
    # The menu uses the string service and a dialog list. Only IDs are observed.
    rt.write(STACK_BASE + 0x400, b"row\0")
    rt.add_stub(0x62E860, lambda _this, _args: STACK_BASE + 0x400,
                argument_count=1, callee_pops=True)

    def append_item(_this, args):
        rt.agenda_ids.append(args[1])
        return 0

    def choose(_this, _args):
        return rt.requested if rt.requested in rt.agenda_ids else -1

    rt.add_stub(0x620600, append_item, argument_count=2, callee_pops=True)
    rt.add_stub(0x61B9D0, choose, argument_count=2, callee_pops=True)
    rt.write(0x95A01C, struct.pack("<33i", *([-1] * 33)))  # all projects unbuilt

    rt.write_int(0x9B9594, TILE_BUFFER)
    rt.write_int(0x6AEF44, 8)
    rt.write_int(0x9B8AF8, 16)
    rt.write_int(0x9B8AFC, 2)
    rt.write_int(0x959FD4, 7)
    rt.write(TECH_OWNERS, bytes(89))
    rt.write(0x95D1A8, bytes(8 * FACTION_STRIDE))
    table = bytearray(89 * TECH_STRIDE)
    for index in range(89):
        struct.pack_into("<ii", table, index * TECH_STRIDE + 36, -1, -1)
    rt.write(TECH_TABLE, bytes(table))


def set_world(rt, v):
    caller = v["caller"]
    rt.write_int(0x959FDC, v["turn"])
    rt.write_int(0x95A0A0, v["governor"])
    rt.write_int(0x9430D4, caller)
    rt.write(0x959FF0, bytes([1 << caller, 254]))
    coasts = v.get("coast", [3] * 7)
    for i, (population, coast) in enumerate(zip(v["populations"], coasts, strict=True)):
        slot = i + 1
        base = bytearray(BASE_STRIDE)
        struct.pack_into("<hhBBB", base, 0, i * 2, 0, slot, slot, population)
        rt.write(BASE + BASE_STRIDE * i, bytes(base))
        rt.write(TILE_BUFFER + 44 * i, bytes([coast << 5, 0]))
        rt.write_int(0x95E200 + slot * FACTION_STRIDE, 1)
        rt.write_int(0x95E20C + slot * FACTION_STRIDE, population)


def agenda(rt, v):
    caller = v["caller"]
    rt.agenda_ids = []
    rt.requested = v["proposal"]
    game_state = int(v["game_done"]) | (0x1080 if v["override"] else 0)
    rt.write_int(0x959FC8, game_state)
    rt.write_int(0x959FA4, 8 if v["diplomatic_victory"] else 0)
    rt.write_int(0x9BA4BC, v["interval"])
    rt.write_int(0x95D5A4 + caller * FACTION_STRIDE, v["last_call"])
    rt.write_int(0x95A0D0 + 4 * rt.requested, v["last_proposal"])
    for i, prerequisite in enumerate(v["prerequisites"]):
        rt.write_int(0x96E228 + 12 * i, prerequisite)
        rt.write_int(0x95A0A4 + 4 * i, v["passes"][i])
        rt.write(TECH_OWNERS + i, bytes([1 << caller if v["known_mask"] & (1 << i) else 0]))
    stack = FRAME - 0x5500
    for offset, value in ((0x53C4, caller), (0x1C, caller), (0x18, 1 << caller),
                          (0x28, 0), (0x2C, 0), (0x14, -1), (0x24, 0)):
        rt.write_int(stack + offset, value)
    stop = rt.segment(AGENDA_LOOP, list(AGENDA_STOPS), registers={"ESP": stack, "EBX": caller, "EDI": 0})
    return {"listed": rt.agenda_ids, "selection_result": AGENDA_STOPS[stop]}


def vote(rt, v):
    caller, proposal = v["caller"], v["proposal"]
    rt.write(0x9B7606, struct.pack("<h", 12))
    rt.write(0x9B7084, struct.pack("<h", 13))
    rt.write(TECH_OWNERS + 12, bytes(v["weapon_tech_owners"]))
    for i, slot in enumerate(SLOTS):
        offset = FACTION_STRIDE * slot
        rt.write_int(0x95D1C0 + offset + caller * 4, RELATIONS[v["relations"][i]] if slot != caller else 0)
        rt.write_int(0x95D584 + offset, v["fight"])
        rt.write(0x95D588 + offset, struct.pack("<4i", *v["priorities"]))
        rt.write_int(0x95D4AC + offset, v["commerce"][i])
        commitment = v["commitments"][i]
        rt.write_int(0x95D5A8 + offset + 4 * proposal, commitment)
        rt.write_int(0x95D5D4 + offset + 4 * proposal, commitment if proposal == 0 else caller)
    rows = []
    for slot in SLOTS:
        score = signed(rt.cdecl(WANTS_PROP, slot, proposal, caller))
        ballot = signed(rt.cdecl(GET_VOTE, slot, proposal, caller))
        rows.append({"slot": slot, "preference": score, "ballot": ballot})
    return {"voters": rows}


def purchase(rt, v):
    buyer, seller, proposal = v["caller"], v["seller"], v["proposal"]
    rt.write_int(0x722D74, 0)  # outside the interactive wait loop
    rt.write_int(0x94974C, v["fear"])
    rt.write_int(0x95D3C8 + buyer * FACTION_STRIDE, v["credits"])
    rt.write_int(0x95D584 + seller * FACTION_STRIDE, v["fight"])
    rt.write_int(0x95D1C0 + seller * FACTION_STRIDE + 4 * buyer, RELATIONS[v["relation"]])
    for i, party in enumerate((buyer, seller)):
        rt.write(0x95D4A4 + party * FACTION_STRIDE, struct.pack("<ii", *v["finance"][2*i:2*i+2]))
    for i, address in enumerate(TECH_OFFERS):
        tech = 10 + i
        rt.write_int(address, -1)
        if i < len(v["offer_weights"]):
            rt.write_int(address, tech)
            rt.write(TECH_TABLE + TECH_STRIDE * tech + 20, struct.pack("<4i", *v["offer_weights"][i]))
            rt.write(TECH_OWNERS + tech, bytes([1 << buyer]))
    stack = FRAME - 0x5500
    for offset, value in ((0x5410, buyer), (0x5414, seller), (0x5418, proposal), (0x541C, v["requested_vote"])):
        rt.write_int(stack + offset, value)
    stop = rt.segment(BUY_VOTE_AFTER_SETUP, list(BUY_STOPS),
                      registers={"ESP": stack, "EBX": buyer, "EBP": seller, "EDI": 0, "EAX": seller})
    terms = stop == 0x5546D4
    return {"decision": BUY_STOPS[stop], "energy_quote": rt.read_int(stack + 0x20) if terms else None,
            "offered_techs": [rt.read_int(a) for a in TECH_OFFERS] if terms else [],
            "vote_requested_in_terms": rt.read_int(stack + 0x541C) if terms else None}


def observe(rt, v):
    set_world(rt, v)
    return {"agenda": agenda, "vote": vote, "purchase": purchase}[v["mode"]](rt, v)
