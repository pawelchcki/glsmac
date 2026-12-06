"""Classic original calendar, scoring, market, ballot and victory observations."""

import struct

from classic_smac.combat import BASE_STRIDE, FACTION_STRIDE, MAP_FIXTURE as MAP_TILES
from classic_smac_deep.diplomacy_pricing import BASES, DEPENDENCIES, FUNCTION, STACK_DISPATCH
from combat_tactical.checkpoints import table
from economy.blocks import Blocks
from planet_events.rules_original import ALGORITHM, RELATIONS, RULE_FLAGS, SLOTS, integer
from classic_smac_events import events as random_events

CALENDAR = ("clear_scenario", 0x5CAD60, 0x5CADA9)
YEAR = ("game_year", 0x5E03A0, 0x5E03AD)
MARKET = ("corner_market", 0x5B6CA0, 0x5B6D1B)
RATING = ("get_rating", 0x5C39C0, 0x5C3A1E)
SCORE = ("compute_score component sum through final score", 0x5C4BEE, 0x5C4CB8)
BALLOT = ("CouncWin::make_resolution through decision", 0x42AF80, 0x42B14C)
VICTORY = ("end_of_game through first faction scan", 0x5398E0, 0x539A97)
ASCENDING = ("ascending", 0x5C4040, 0x5C404F)
TRANSCENDING = ("transcending", 0x5C3FF0, 0x5C4036)
STACK = 0x1000000
FRAME = STACK + 0x800
YEAR_FIELDS = 0x959F00
FUNCTIONS = (CALENDAR, YEAR, MARKET, FUNCTION, *DEPENDENCIES, RATING, SCORE, BALLOT,
             VICTORY, ASCENDING, TRANSCENDING, *random_events.FUNCTIONS)


def calendar(oracle, d):
    field = (YEAR_FIELDS, YEAR_FIELDS + 24)
    fixture = [(YEAR_FIELDS, bytes([0xA5]) * 24), integer(0x959FCC, d["difficulty"]),
               (0x9BA544, struct.pack("<iii", d["start"], d["early_end"], d["late_end"]))]
    _, (raw,) = oracle.execute(ALGORITHM, (), fixture, function=CALENDAR, mutable=(field,), readback=(field,))
    victory_goal, sudden_death, objective_points, victory_bonus, start, end = struct.unpack("<6i", raw)
    year = oracle.execute(ALGORITHM, (d["turn"],), [integer(0x959F10, start)], function=YEAR)
    return {"start_year": start, "retirement_year": end, "mission_year": year,
            "victory_goal": victory_goal, "sudden_death_goal": sudden_death,
            "objective_points": objective_points, "victory_bonus": victory_bonus}


def market(oracle, d):
    buyer = d["buyer"]
    bases = d["bases"]
    fields = [integer(0x959FD4, len(bases)), integer(0x9B8AF8, 64), integer(0x9B8AFC, 8),
              integer(0x6AEF44, 32), integer(0x9B8B14, d["flat"]), integer(0x9B9594, MAP_TILES),
              integer(0x959FD0, 0), integer(0x949308, 0), integer(0x959FF0, 1 << buyer)]
    for slot, relation, credits in zip(SLOTS, d["relations"], d["credits"], strict=True):
        offset = FACTION_STRIDE * slot
        treaties = [0] * 8
        treaties[buyer] = RELATIONS[relation]
        fields.extend([(0x95D1C0 + offset, struct.pack("<8i", *treaties)),
                       integer(0x95D3C8 + offset, credits), integer(0x95F218 + offset, 0),
                       integer(0x95D4AC + offset, 0), integer(0x95D1B0 + offset, 3)])
    fields.append(integer(0x95D384 + FACTION_STRIDE * buyer, 0))
    tiles = bytearray(32 * 8 * 44)
    for i, row in enumerate(bases):
        x, y = 2 * ((11 * i) % 32), 2 * (i % 4)
        record = bytearray(BASE_STRIDE)
        struct.pack_into("<hhBBB", record, 0, x, y, row["owner"], row["owner"], row["population"])
        record[140] = 2 if row["hq"] else 0
        fields.append((BASES + i * BASE_STRIDE, bytes(record)))
        tiles[44 * (y * 32 + x // 2) + 8] = 1
    fields.append((MAP_TILES, bytes(tiles)))
    for slot in (2, 6):
        fields.append(table(oracle.image, STACK_DISPATCH + 4 * slot, 4))
    price = oracle.execute(ALGORITHM, (buyer,), fields, function=MARKET,
                           dependencies=tuple(f[1:] for f in (FUNCTION, *DEPENDENCIES)),
                           allow_argument_writes=True, instruction_limit=60000, timeout_microseconds=2000000)
    return {"energy_quote": price}


def checkpoint(oracle, function, fields, mutable, args, registers):
    stack = bytearray(0x1000)
    struct.pack_into(f"<{len(args)}i", stack, FRAME - STACK + 4, *args)
    mutable = [(STACK, STACK + len(stack)), *mutable]
    machine = Blocks(oracle.image, [function[1:]], [(STACK, bytes(stack)), *fields], mutable)
    machine.run(*function[1:], {"esp": FRAME, **registers})
    return machine


def ballot(oracle, d):
    council = 0x700000
    state = bytearray(0xB00)
    struct.pack_into("<iii", state, 0xA1C, 1, 1, 0)  # proposal, named candidate, pending
    codes = {"yes": -1, "no": -2, "absent": -5}
    for slot, vote, weight in zip(SLOTS, d["ballots"], d["weights"], strict=True):
        struct.pack_into("<i", state, 0xA54 + 4 * slot, codes[vote])
        struct.pack_into("<i", state, 0xA74 + 4 * slot, weight)
    fields = [(council, state), integer(0x95A0A0, -1), (0x959FF1, bytes([d["living"]]))]
    machine = checkpoint(oracle, BALLOT, fields, [(council + 0xA24, council + 0xA28)], [1], {"ecx": council})
    frame = machine.reg("esp")
    return {"yes_weight": machine.i32(frame + 0x10), "total_weight": machine.i32(frame + 0x14),
            "opposing_weight": machine.i32(frame + 0x1C), "resolution": machine.i32(council + 0xA24)}


def victory(oracle, d):
    player = d["player"]
    fields = [integer(0x959FC8, 0), integer(0x9BA558, 0), integer(0x959FE0, d["year"]),
              integer(0x959F14, d["end"]), integer(0x959FDC, d["turn"]), integer(0x9430D4, player),
              integer(0x959FA4, 0x1000 if d["cooperative"] else 0), integer(0x959F04, 0),
              integer(0x959FF0, (1 << player) | (d["living"] << 8))]
    mutable = [(0x959FC8, 0x959FCC), (0x9BA558, 0x9BA55C)]
    flag_cells = []
    for slot in SLOTS:
        offset = slot * FACTION_STRIDE
        flags = 0x95D1A8 + offset
        flag_cells.append(flags)
        fields.extend([integer(flags, 0),
                       integer(flags + 0x206C, d["market_turns"][slot - 1]),
                       integer(flags + 0x2070, d["investments"][slot - 1]),
                       integer(0x95D1C0 + offset + player * 4, int(bool(d["pacts"] & (1 << slot))))])
        mutable.append((flags, flags + 4))
    machine = checkpoint(oracle, VICTORY, fields, mutable, [1], {})
    return {"victory_type": machine.i32(0x9BA558), "game_state": machine.i32(0x959FC8),
            "faction_flags": [machine.i32(address) for address in flag_cells]}


def score(oracle, d):
    # The caller supplies one earned score component. The executable totals
    # all nine entries, applies the world adjustment, and writes the score.
    offset = FACTION_STRIDE * d["faction"]
    rules = sum(bit for key, bit in RULE_FLAGS.items() if d[key])
    score_addr = 0x95F234 + offset
    components, total = 0x700000, 0x700100
    stack = bytearray(0x1000)
    struct.pack_into("<i", stack, FRAME - STACK + 0x4C, total)
    fixture = [(STACK, stack), (components, struct.pack("<9i", d["points"], *([0] * 8))),
               integer(total, 0), integer(score_addr, -1), integer(0x9B9540, d["native_life"]),
               integer(0x959FC8, d["scenario"] * 0x10 | d["cheated"] * 0x20), integer(0x959FA4, rules)]
    mutable = [(components, components + 36), (total, total + 4), (score_addr, score_addr + 4)]
    machine = Blocks(oracle.image, [SCORE[1:]], fixture, mutable)
    machine.run(*SCORE[1:], {"esp": FRAME, "ebp": components, "ebx": offset})
    stored = machine.i32(score_addr)
    fields = [integer(0x95D1B0 + offset, d["difficulty"]), integer(0x959FA4, rules)]
    rating = oracle.execute(ALGORITHM, (d["faction"], stored), fields, function=RATING)
    return {"components": list(struct.unpack("<9i", machine.read(components, 36))),
            "total": machine.i32(total), "faction_score": stored, "rating": rating}


def observe(oracle, d):
    op = d["operation"]
    if op in ("event_clock", "event_draw"):
        return random_events.observe(oracle, d)
    if op == "rating":
        mask = sum(bit for key, bit in RULE_FLAGS.items() if d[key])
        fields = [integer(0x95D1B0 + FACTION_STRIDE * d["faction"], d["difficulty"]), integer(0x959FA4, mask)]
        return {"rating": oracle.execute(ALGORITHM, (d["faction"], d["points"]), fields, function=RATING)}
    if op == "transcending":
        fields = [integer(0x95A098, d["voice_site"]), integer(0x959FD4, len(d["bases"]))]
        for i, row in enumerate(d["bases"]):
            base = BASES + i * BASE_STRIDE
            fields.extend([(base + 4, bytes([row["owner"]])), integer(base + 0x50, row["production"])])
        return {"ascending": oracle.execute(ALGORITHM, (), fields, function=ASCENDING),
                "transcending": [oracle.execute(ALGORITHM, (slot,), fields, function=TRANSCENDING) for slot in SLOTS]}
    return {"calendar": calendar, "market": market, "ballot": ballot, "victory": victory, "score": score}[op](oracle, d)
