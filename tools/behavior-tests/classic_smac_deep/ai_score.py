"""Record compute_score for a two-base world with one cached home base."""

import struct

from ai_mapgen.score_original import ALGORITHM, COMPONENTS, OBJECTIVES, RELATIONS, words
from classic_smac.core import FACTIONS, FACTION_STRIDE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from protocol import ProtocolError

SCORE = ("compute_score", 0x5C4580, 0x5C4CC0)
DEPS = (("num_objectives", 0x5C3AD0, 0x5C3F58), ("has_tech", 0x5D17B0, 0x5D1815),
        ("set_base", 0x4F92A0, 0x4F92BF), ("base_compute (cache hit)", 0x501570, 0x5015A4))

BASES = 0x96F1B0


def observe(oracle, v):
    if v["operation"] == "rankings":
        return observe_rankings(oracle, v)
    actor = v["faction"]
    rival = actor % 7 + 1
    factions = bytearray(8 * FACTION_STRIDE)

    def field(slot, address, value):
        struct.pack_into("<i", factions, slot * FACTION_STRIDE + address - FACTIONS, value)

    field(actor, FACTIONS, v["player_flags"])
    field(actor, 0x95D1B0, v["faction_difficulty"])
    field(actor, 0x95D510, v["thoughts"])
    field(actor, 0x95D3C8, v["credits"])
    field(actor, 0x95E20C, v["home_pop"])
    field(rival, 0x95E20C, v["rival_pop"])
    field(actor, 0x95D268, int(v["sanctions"]))
    field(actor, 0x95D1C0 + 4 * rival, RELATIONS[v["relations"]] & 1)
    field(rival, 0x95D1C0 + 4 * actor, RELATIONS[v["relations"]])

    bases = bytearray(2 * 304)
    for i, (owner, pop) in enumerate(((actor, v["home_pop"]), (rival, v["rival_pop"]))):
        bases[304 * i + 4] = owner
        bases[304 * i + 6] = pop
    struct.pack_into("<I", bases, 52, 0x8000 if v["marked"] else 0)
    projects = [-1] * 33
    projects[:v["projects"]] = [0] * v["projects"]
    projects[32] = {"none": -1, "home": 0, "rival": 1}[v["ascent"]]
    commerce = [0] * 8
    commerce[rival] = v["commerce"]
    state = (int(v["scenario"]) * 0x10 | int(v["cheated"]) * 0x20
             | int(v["conquest"]) * 0x2000 | OBJECTIVES[v["objective"]])
    rules = 2 | int(v["cooperative"]) * 0x1000 | int(v["ironman"]) * 0x400
    owners = bytes([1 << actor] * v["owned_prefix"] + [0] * (89 - v["owned_prefix"]))
    fixture = [
        (FACTIONS, bytes(factions)), (BASES, bytes(bases)), (TECH_TABLE, bytes(TECH_STRIDE * 89)),
        (TECH_OWNERS, owners), (0x95A01C, words(*projects)), (0x959FA4, words(rules)),
        (0x959FC8, words(state)), (0x959FD0, words(0, 2)), (0x959FDC, words(v["turn"])),
        (0x959FF1, bytes([(1 << actor) | (1 << rival)])), (0x9B9540, words(v["native_life"])),
        (0x959F00, words(v["threshold"], 9999, v["objective_weight"], 375)),
        (0x9B8AF8, words(16)), (0x6AAE18, words(1, 0)), (0x918618, words(*commerce)),
        (0x918720, words(BASES + 304)), (0x95A268, words(*([-1] * 9))),
    ]
    offset = actor * FACTION_STRIDE
    ranges = ((0x95F234 + offset, 0x95F238 + offset),
              (0x95F23C + offset, 0x95F264 + offset),
              (0x95A268, 0x95A28C), (0x6AAE18, 0x6AAE1C), (0x918720, 0x918724))
    _, raw = oracle.execute(ALGORITHM, (actor, 0, 0, 0), fixture, function=SCORE,
                            dependencies=tuple(fn[1:] for fn in DEPS), mutable=ranges,
                            readback=ranges, allow_argument_writes=True, instruction_limit=30000,
                            timeout_microseconds=1_000_000)
    stored, = struct.unpack("<i", raw[0])
    total, *parts = struct.unpack("<10i", raw[1])
    bonus, *populations = struct.unpack("<9i", raw[2])
    current_base, = struct.unpack("<i", raw[3])
    pointer, = struct.unpack("<I", raw[4])
    if pointer != BASES + current_base * 304 or current_base not in (0, 1):
        raise ProtocolError("invalid selected base after score")
    return {"stored_score": stored, "total": total, "components": dict(zip(COMPONENTS, parts, strict=True)),
            "bonus_pool": bonus, "bonus_population_slots": populations, "selected_base": current_base}


RANKINGS = ("rankings", 0x5C4050, 0x5C457E)
RANK_DEPS = (("great_satan (small empire)", 0x54EC40, 0x54ECC0),
             ("climactic_battle", 0x54EE90, 0x54EF34),
             ("aah_ooga (diplomatic victory disabled)", 0x54ED80, 0x54ED92))


def observe_rankings(oracle, v):
    factions = bytearray(8 * FACTION_STRIDE)
    rank_fields = []
    for slot in range(8):
        offset = FACTION_STRIDE * slot
        rank_fields.append((FACTIONS + offset + 4, FACTIONS + offset + 8))
        struct.pack_into("<i", factions, offset + 4, -2)
        if slot:
            pop = v["population"][slot - 1]
            struct.pack_into("<i", factions, offset + 0x95E20C - FACTIONS, pop)
            struct.pack_into("<i", factions, offset + 0x95F21C - FACTIONS, pop)
            factions[offset + 0x95D9FC - FACTIONS] = v["unit_counts"][slot - 1]
    designs = bytearray(512 * 52)
    # One selectable predefined design, cost 5, with a matching active custom
    # prototype as the weapon-strength reference. Every other design is inert.
    designs[41] = 5
    struct.pack_into("<h", designs, 50, -1)
    struct.pack_into("<H", designs, 64 * 52 + 48, 5)
    techs = bytearray(89 * TECH_STRIDE)
    struct.pack_into("<4i", techs, 20, 1, 2, 3, 4)
    turn = v["turn"]
    history = 0x955744 + 16 * min(turn, 999)
    fixture = [(FACTIONS, bytes(factions)), (0x9B01E8, bytes(designs)),
               (TECH_TABLE, bytes(techs)), (TECH_OWNERS, bytes([v["tech_owners"]]) + bytes(88)),
               (0x9B6FB0, bytes([v["offense"] & 255])),
               (0x959FF0, bytes([v["human"], v["alive"], 0, 0])),
               (0x959FDC, words(turn)), (0x959FD0, words(0, 0)), (0x959FA4, words(0)),
               (0x95A01C, words(*([-1] * 33))), (0x959FC8, words(0)),
               (0x959F00, words(1 if v["objective_only"] else 9999, 9999, 0)),
               (0x9B8AF8, words(16)), (history, struct.pack("<8h", *([-3] * 8))),
               (0x94FA20, words(*([0] * 8))), (0x959FF4, words(*([-2] * 10)))]
    ranges = ((0x94FA20, 0x94FA40), (history, history + 16), (0x959FF4, 0x95A01C),
              (0x959FC8, 0x959FCC), *rank_fields)
    _, raw = oracle.execute(ALGORITHM, (int(v["sort"]),), fixture, function=RANKINGS,
                            dependencies=tuple(fn[1:] for fn in (DEPS[0], DEPS[1], *RANK_DEPS)),
                            mutable=ranges, readback=ranges, instruction_limit=100000,
                            timeout_microseconds=1_500_000, allow_argument_writes=True)
    order = struct.unpack("<10i", raw[2])
    return {"might_slots": list(struct.unpack("<8i", raw[0])),
            "history_slots": list(struct.unpack("<8h", raw[1])),
            "factions_by_rank": list(order[:8]), "first_human": order[8], "last_human": order[9],
            "game_state": struct.unpack("<I", raw[3])[0],
            "rank_by_faction": [struct.unpack("<i", data)[0] for data in raw[4:]]}
