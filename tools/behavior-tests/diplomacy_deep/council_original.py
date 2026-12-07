"""Measure Council agenda entries, selection gates, AI votes and vote-purchase terms."""

import struct

from base_lifecycle.runtime import BASE, BASE_STRIDE, FACTION_STRIDE, FRAME, run
from original import TECH_OWNERS, TECH_STRIDE, TECH_TABLE, _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import STACK_BASE

ALGORITHM = "diplomacy.council_agenda_votes_and_terms.v1"
SLOTS = range(1, 8)
PROPOSALS = range(11)
WANTS_PROP = 0x52AEB0
GET_VOTE = 0x52BE60
AGENDA_LOOP = 0x52CDB4
AGENDA_STOPS = {
    0x52D29A: "empty_agenda", 0x52D4E4: "no_selection", 0x52D43C: "alien_objection",
    0x52D5BA: "caller_cooldown", 0x52D6E2: "proposal_cooldown", 0x52D7D1: "may_proceed",
}
BUY_VOTE_AFTER_SETUP = 0x53EBA7
BUY_STOPS = {
    0x53ECEB: "hostile_relations", 0x53F094: "vote_for_seller",
    0x53F139: "refused", 0x53F46A: "terms",
}
TECH_OFFERS = (0x93FAA8, 0x93FA18, 0x93FA1C, 0x93FA28)
RELATIONS = {"neutral": 0, "treaty": 2, "pact": 3, "vendetta": 16,
             "blood_truce": 4, "surrendered_pact": 0x02000003}
TILE_BUFFER = STACK_BASE


def vector(values, size, low, high, name):
    if not isinstance(values, list) or len(values) != size:
        raise ProtocolError(f"{name} requires {size} entries")
    for item in values:
        _integer(item, low, high, name)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported Council contract")
    v = case["input"]
    mode = v.get("mode") if isinstance(v, dict) else None
    if mode not in ("agenda", "vote", "purchase"):
        raise ProtocolError("unknown Council mode")
    common = {"mode", "caller", "proposal", "turn", "governor", "populations"}
    _integer(v.get("caller"), 1, 7, "caller")
    _integer(v.get("turn"), 1, 600, "turn")
    _integer(v.get("proposal"), 0, 9, "proposal")
    if mode == "agenda":
        _fields(v, common | {"prerequisites", "known_mask", "passes", "last_call", "last_proposal",
                             "interval", "alien_mask", "diplomatic_victory", "game_done", "override"})
        vector(v["prerequisites"], 11, -2, 10, "prerequisites")
        vector(v["passes"], 11, 0, 10, "passes")
        for key in ("last_call", "last_proposal"):
            _integer(v[key], -9999, v["turn"], key)
        _integer(v["interval"], 0, 80, "interval")
        _integer(v["known_mask"], 0, (1 << 11) - 1, "known_mask")
        _integer(v["alien_mask"], 0, 254, "alien_mask")
        if v["alien_mask"] & (1 | 1 << v["caller"]):
            raise ProtocolError("the human Council caller must be a non-alien playable faction")
        for key in ("diplomatic_victory", "game_done", "override"):
            if type(v[key]) is not bool:
                raise ProtocolError(f"{key} must be boolean")
    else:
        _fields(v, common | ({"relations", "fight", "priorities", "coast", "commitments",
                              "commerce", "weapon_tech_owners"} if mode == "vote" else
                             {"seller", "relation", "fight", "credits", "finance", "fear",
                              "requested_vote", "offer_weights"}))
        _integer(v["fight"], -1, 1, "fight")
        if mode == "vote":
            if not isinstance(v["relations"], list) or len(v["relations"]) != 7:
                raise ProtocolError("expected seven directed relations")
            for relation in v["relations"]:
                if not isinstance(relation, str) or relation not in RELATIONS:
                    raise ProtocolError("unknown relation")
            vector(v["priorities"], 4, 0, 1, "priorities")
            vector(v["coast"], 7, 0, 4, "coast")
            vector(v["commerce"], 7, 0, 8, "commerce")
            vector(v["weapon_tech_owners"], 2, 0, 254, "weapon_tech_owners")
            if any(mask & 1 for mask in v["weapon_tech_owners"]):
                raise ProtocolError("tech owners must be playable")
            vector(v["commitments"], 7, 0 if v["proposal"] == 0 else -3,
                   7 if v["proposal"] == 0 else 0, "commitments")
        else:
            _integer(v["seller"], 1, 7, "seller")
            if v["seller"] == v["caller"]:
                raise ProtocolError("vote purchase needs two parties")
            if not isinstance(v["relation"], str) or v["relation"] not in RELATIONS:
                raise ProtocolError("unknown relation")
            _integer(v["credits"], 0, 100000, "credits")
            vector(v["finance"], 4, 0, 1000, "finance")
            if v["proposal"] == 0:
                _integer(v["requested_vote"], 1, 7, "candidate")
            else:
                _integer(v["requested_vote"], -2, -1, "requested_vote")
            _integer(v["fear"], 0, 5, "fear")
            weights = v["offer_weights"]
            if not isinstance(weights, list) or len(weights) > 4:
                raise ProtocolError("expected up to four technology offers")
            for row in weights:
                vector(row, 4, 0, 12, "offer weights")
    _integer(v["governor"], -1, 7, "governor")
    vector(v["populations"], 7, 1, 127, "populations")
    return v


def initialize(rt):
    # The menu uses the string service and a dialog list. Only IDs are observed.
    rt.write(STACK_BASE + 0x400, b"row\0")
    rt.add_stub(0x6169A0, lambda _this, _args: STACK_BASE + 0x400,
                argument_count=1, callee_pops=True)

    def append_item(_this, args):
        rt.agenda_ids.append(args[1])
        return 0

    def choose(_this, _args):
        return rt.requested if rt.requested in rt.agenda_ids else -1

    rt.add_stub(0x612A70, append_item, argument_count=2, callee_pops=True)
    rt.add_stub(0x602600, choose, argument_count=2, callee_pops=True)
    rt.write(0x9A6514, struct.pack("<64i", *([-1] * 64)))  # all projects unbuilt
    rt.write_int(0x9A6488, 1)
    rt.write_int(0x94A30C, TILE_BUFFER)
    rt.write_int(0x68FAF0, 8)
    rt.write_int(0x949870, 16)
    rt.write_int(0x949874, 2)
    rt.write_int(0x9A64CC, 7)
    rt.write(TECH_OWNERS, bytes(89))
    rt.write(0x96C9E0, bytes(8 * FACTION_STRIDE))
    table = bytearray(89 * TECH_STRIDE)
    for index in range(89):
        struct.pack_into("<ii", table, index * TECH_STRIDE + 36, -1, -1)
    rt.write(TECH_TABLE, bytes(table))


def set_world(rt, v):
    caller = v["caller"]
    rt.write_int(0x9A64D4, v["turn"])
    rt.write_int(0x9A6614, v["governor"])
    rt.write_int(0x939284, caller)
    rt.write(0x9A64E8, bytes([1 << caller, 254]))
    coasts = v.get("coast", [3] * 7)
    for i, (population, coast) in enumerate(zip(v["populations"], coasts, strict=True)):
        slot = i + 1
        base = bytearray(BASE_STRIDE)
        struct.pack_into("<hhBBB", base, 0, i * 2, 0, slot, slot, population)
        rt.write(BASE + BASE_STRIDE * i, bytes(base))
        rt.write(TILE_BUFFER + 44 * i, bytes([coast << 5, 0]))
        rt.write_int(0x96DA3C + slot * FACTION_STRIDE, 1)
        rt.write_int(0x96DA48 + slot * FACTION_STRIDE, population)


def agenda(rt, v):
    caller = v["caller"]
    rt.agenda_ids = []
    rt.requested = v["proposal"]
    game_state = int(v["game_done"]) | (0x1080 if v["override"] else 0)
    rt.write_int(0x9A64C0, game_state)
    rt.write_int(0x9A649C, 8 if v["diplomatic_victory"] else 0)
    rt.write_int(0x9497CC, v["interval"])
    rt.write_int(0x96CDDC + caller * FACTION_STRIDE, v["last_call"])
    rt.write_int(0x9A6644 + 4 * rt.requested, v["last_proposal"])
    for slot in SLOTS:
        rt.write_int(0x946F58 + slot * 0x59C, 128 if v["alien_mask"] & (1 << slot) else 0)
    for i, prerequisite in enumerate(v["prerequisites"]):
        rt.write_int(0x9A6830 + 12 * i, prerequisite)
        rt.write_int(0x9A6618 + 4 * i, v["passes"][i])
        rt.write(TECH_OWNERS + i, bytes([1 << caller if v["known_mask"] & (1 << i) else 0]))
    for offset, value in ((8, caller), (-0x1C, caller), (-0x18, 1 << caller),
                          (-0x14, 0), (-0x30, 0)):
        rt.write_int(FRAME + offset, value)
    stop = rt.segment(AGENDA_LOOP, list(AGENDA_STOPS), registers={"EBX": caller, "EDI": 0})
    return {"listed": rt.agenda_ids, "selection_result": AGENDA_STOPS[stop]}


def signed(word):
    return struct.unpack("<i", struct.pack("<I", word))[0]


def vote(rt, v):
    caller, proposal = v["caller"], v["proposal"]
    rt.write(0x94A83E, struct.pack("<h", 12))
    rt.write(0x94AF6C, struct.pack("<h", 13))
    rt.write(TECH_OWNERS + 12, bytes(v["weapon_tech_owners"]))
    for i, slot in enumerate(SLOTS):
        offset = FACTION_STRIDE * slot
        rt.write_int(0x96C9F8 + offset + caller * 4, RELATIONS[v["relations"][i]] if slot != caller else 0)
        rt.write_int(0x96CDBC + offset, v["fight"])
        rt.write(0x96CDC0 + offset, struct.pack("<4i", *v["priorities"]))
        rt.write_int(0x96CCE4 + offset, v["commerce"][i])
        commitment = v["commitments"][i]
        rt.write_int(0x96CDE0 + offset + 4 * proposal, commitment)
        rt.write_int(0x96CE0C + offset + 4 * proposal, commitment if proposal == 0 else caller)
    rows = []
    for slot in SLOTS:
        score = signed(rt.cdecl(WANTS_PROP, slot, proposal, caller))
        ballot = signed(rt.cdecl(GET_VOTE, slot, proposal, caller))
        rows.append({"slot": slot, "preference": score, "ballot": ballot})
    return {"voters": rows}


def purchase(rt, v):
    buyer, seller, proposal = v["caller"], v["seller"], v["proposal"]
    rt.write_int(0x703DE0, 0)  # outside the interactive wait loop
    rt.write_int(0x93FA98, v["fear"])
    rt.write_int(0x96CC00 + buyer * FACTION_STRIDE, v["credits"])
    rt.write_int(0x96CDBC + seller * FACTION_STRIDE, v["fight"])
    rt.write_int(0x96C9F8 + seller * FACTION_STRIDE + 4 * buyer, RELATIONS[v["relation"]])
    for i, party in enumerate((buyer, seller)):
        rt.write(0x96CCDC + party * FACTION_STRIDE, struct.pack("<ii", *v["finance"][2*i:2*i+2]))
    for i, address in enumerate(TECH_OFFERS):
        tech = 10 + i
        rt.write_int(address, -1)
        if i < len(v["offer_weights"]):
            rt.write_int(address, tech)
            rt.write(TECH_TABLE + TECH_STRIDE * tech + 20, struct.pack("<4i", *v["offer_weights"][i]))
            rt.write(TECH_OWNERS + tech, bytes([1 << buyer]))
    for offset, value in ((8, buyer), (12, seller), (16, proposal), (20, v["requested_vote"])):
        rt.write_int(FRAME + offset, value)
    stop = rt.segment(BUY_VOTE_AFTER_SETUP, list(BUY_STOPS),
                      registers={"EBX": buyer, "EDI": seller, "ESI": 0})
    terms = stop == 0x53F46A
    return {"decision": BUY_STOPS[stop], "energy_quote": rt.read_int(FRAME + 12) if terms else None,
            "offered_techs": [rt.read_int(a) for a in TECH_OFFERS] if terms else [],
            "vote_requested_in_terms": rt.read_int(FRAME + 20) if terms else None}


def observe(rt, v):
    set_world(rt, v)
    return {"agenda": agenda, "vote": vote, "purchase": purchase}[v["mode"]](rt, v)


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize))
