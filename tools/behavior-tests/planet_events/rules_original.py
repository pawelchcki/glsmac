"""Measure calendar, victory and score helpers on the pinned Alien Crossfire image."""

from pathlib import Path
import struct

from diplomacy_probe import pricing_original
from economy import blocks
from economy.reference_runner import run_contract
from planet_events import random_events
from diplomacy_probe.pricing_original import BASES, BASE_STRIDE, DEPENDENCIES, FUNCTION, MAP_TILES
from economy.blocks import Blocks
from original import FACTION_STRIDE, _integer
from protocol import ProtocolError, _fields

ALGORITHM = "planet_events.game_rules.v1"
CALENDAR = ("clear_scenario", 0x5B38D0, 0x5B3919)
YEAR = ("game_year", 0x5C89A0, 0x5C89B0)
MARKET = ("corner_market", 0x59EE50, 0x59EEDD)
RATING = ("get_rating", 0x5ABFF0, 0x5AC051)
SCORE = ("compute_score from component sum to final faction score", 0x5AD2D8, 0x5AD3A6)
BALLOT = ("CouncWin::make_resolution through decision", 0x424410, 0x4245EE)
VICTORY = ("end_of_game through first faction scan", 0x524870, 0x524B39)
ASCENDING = ("ascending", 0x5AC680, 0x5AC68F)
TRANSCENDING = ("transcending", 0x5AC630, 0x5AC67A)
SLOTS = range(1, 8)
STACK = 0x1000000
FRAME = STACK + 0x800
YEAR_FIELDS = 0x94B4C0
RULE_FLAGS = {"intense_rivalry": 0x40, "blind_research": 0x200, "iron_man": 0x400,
              "tech_stagnation": 0x20, "spoils_of_war": 0x4000}
RELATIONS = {"none": 0, "pact": 1, "surrender": 0x2000000, "both": 0x2000001}


def integer(address, value):
    return address, struct.pack("<i", value)


def ranged(data, bounds):
    for key, (low, high) in bounds.items():
        _integer(data[key], low, high, key)


def boolean(data, *keys):
    for key in keys:
        if type(data[key]) is not bool:
            raise ProtocolError(f"{key} must be boolean")


def roster(value, name):
    if not isinstance(value, list) or len(value) != 7:
        raise ProtocolError(f"{name} must supply seven faction slots")


def validate_input(d):
    op = d.get("operation")
    if op in ("event_clock", "event_draw"):
        return random_events.validate(d)
    if op == "calendar":
        bounds = {"difficulty": (0, 5), "start": (0, 9999), "early_end": (0, 9999),
                  "late_end": (0, 9999), "turn": (-1, 9999)}
        _fields(d, {"operation", *bounds})
        ranged(d, bounds)
    elif op == "rating":
        _fields(d, {"operation", "faction", "points", "difficulty", *RULE_FLAGS})
        ranged(d, {"faction": (1, 7), "difficulty": (0, 5), "points": (0, 100000)})
        boolean(d, *RULE_FLAGS)
    elif op == "score":
        _fields(d, {"operation", "faction", "points", "difficulty", "native_life", "scenario", "cheated", *RULE_FLAGS})
        ranged(d, {"faction": (1, 7), "difficulty": (0, 5), "points": (0, 100000), "native_life": (0, 2)})
        boolean(d, "scenario", "cheated", *RULE_FLAGS)
    elif op == "market":
        _fields(d, {"operation", "buyer", "bases", "relations", "credits", "flat"})
        _integer(d["buyer"], 1, 7, "buyer")
        boolean(d, "flat")
        for field in ("relations", "credits"):
            roster(d[field], field)
        for val in d["credits"]:
            _integer(val, 0, 20000, "credits")
        if any(not isinstance(val, str) or val not in RELATIONS for val in d["relations"]):
            raise ProtocolError("unknown relation toward the buyer")
        if not isinstance(d["bases"], list) or len(d["bases"]) > 24:
            raise ProtocolError("expected at most 24 bases")
        for row in d["bases"]:
            _fields(row, {"owner", "population", "hq"})
            ranged(row, {"owner": (1, 7), "population": (1, 127)})
            boolean(row, "hq")
        hqs = [base["owner"] for base in d["bases"] if base["hq"]]
        if len(set(hqs)) != len(hqs):
            raise ProtocolError("only one headquarters per faction")
    elif op == "ballot":
        _fields(d, {"operation", "ballots", "weights", "living", "aliens"})
        for key in ("ballots", "weights"):
            roster(d[key], key)
        for vote in d["ballots"]:
            if vote not in ("yes", "no", "absent"):
                raise ProtocolError("unknown ballot")
        for weight in d["weights"]:
            _integer(weight, 0, 10000, "vote weight")
        for key in ("living", "aliens"):
            _integer(d[key], 0, 254, key)
            if d[key] & 1:
                raise ProtocolError("slot zero cannot vote")
    elif op == "victory":
        _fields(d, {"operation", "turn", "year", "end", "player", "living", "pacts",
                    "cooperative", "market_turns", "investments"})
        ranged(d, {"turn": (1, 1000), "year": (1, 9999), "end": (1, 9999), "player": (1, 7),
                   "living": (0, 254), "pacts": (0, 254)})
        if (d["living"] | d["pacts"]) & 1:
            raise ProtocolError("slot zero cannot participate")
        if not d["living"] & (1 << d["player"]):
            raise ProtocolError("the current player must be alive")
        boolean(d, "cooperative")
        for name in ("market_turns", "investments"):
            roster(d[name], name)
            for value in d[name]:
                _integer(value, 0, 20000, name)
    elif op == "transcending":
        _fields(d, {"operation", "voice_site", "bases"})
        bases = d["bases"]
        if not isinstance(bases, list) or len(bases) > 24:
            raise ProtocolError("expected up to 24 base production slots")
        _integer(d["voice_site"], -1, len(bases) - 1, "voice_site")
        for row in bases:
            _fields(row, {"owner", "production"})
            ranged(row, {"owner": (1, 7), "production": (-102, 127)})
    else:
        raise ProtocolError("unknown rules operation")
    return d


def calendar(oracle, d):
    field = (YEAR_FIELDS, YEAR_FIELDS + 24)
    fixture = [(YEAR_FIELDS, bytes([0xA5]) * 24), integer(0x9A64C4, d["difficulty"]),
               (0x949854, struct.pack("<iii", d["start"], d["early_end"], d["late_end"]))]
    _, (raw,) = oracle.execute(ALGORITHM, (), fixture, function=CALENDAR, mutable=(field,), readback=(field,))
    victory_goal, sudden_death, objective_points, victory_bonus, start, end = struct.unpack("<6i", raw)
    year = oracle.execute(ALGORITHM, (d["turn"],), [integer(0x94B4D0, start)], function=YEAR)
    return {"start_year": start, "retirement_year": end, "mission_year": year,
            "victory_goal": victory_goal, "sudden_death_goal": sudden_death,
            "objective_points": objective_points, "victory_bonus": victory_bonus}


def market(oracle, d):
    buyer = d["buyer"]
    bases = d["bases"]
    fields = [integer(0x9A64CC, len(bases)), integer(0x949870, 64), integer(0x949874, 8),
              integer(0x68FAF0, 32), integer(0x94988C, d["flat"]), integer(0x94A30C, MAP_TILES),
              integer(0x9A64C8, 0), integer(0x93F660, 0), integer(0x9A64E8, 1 << buyer)]
    for slot, relation, credits in zip(SLOTS, d["relations"], d["credits"], strict=True):
        offset = FACTION_STRIDE * slot
        treaties = [0] * 8
        treaties[buyer] = RELATIONS[relation]
        fields.extend([(0x96C9F8 + offset, struct.pack("<8i", *treaties)),
                       integer(0x96CC00 + offset, credits), integer(0x96EA60 + offset, 0),
                       integer(0x96CCE4 + offset, 0), integer(0x96C9E8 + offset, 3)])
    fields.append(integer(0x96CBBC + FACTION_STRIDE * buyer, 0))
    tiles = bytearray(32 * 8 * 44)
    for i, row in enumerate(bases):
        x, y = 2 * ((11 * i) % 32), 2 * (i % 4)
        record = bytearray(BASE_STRIDE)
        struct.pack_into("<hhBBB", record, 0, x, y, row["owner"], row["owner"], row["population"])
        record[140] = 2 if row["hq"] else 0
        fields.append((BASES + i * BASE_STRIDE, bytes(record)))
        tiles[44 * (y * 32 + x // 2) + 8] = 1
    fields.append((MAP_TILES, bytes(tiles)))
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
    fields = [(council, state), integer(0x9A6614, -1), (0x9A64E9, bytes([d["living"]]))]
    fields.extend((0x946F58 + slot * 0x59C, bytes([0x80 if d["aliens"] & (1 << slot) else 0]))
                  for slot in SLOTS)
    machine = checkpoint(oracle, BALLOT, fields, [(council + 0xA24, council + 0xA28)], [1], {"ecx": council})
    frame = machine.reg("ebp")
    return {"yes_weight": machine.i32(frame - 4), "total_weight": machine.i32(frame - 8),
            "opposing_weight": machine.i32(frame - 0x14), "resolution": machine.i32(council + 0xA24)}


def victory(oracle, d):
    player = d["player"]
    fields = [integer(0x9A64C0, 0), integer(0x9B206C, 0), integer(0x9A64D8, d["year"]),
              integer(0x94B4D4, d["end"]), integer(0x9A64D4, d["turn"]), integer(0x939284, player),
              integer(0x9A649C, 0x1000 if d["cooperative"] else 0), integer(0x94B4C4, 0),
              integer(0x949868, 3), integer(0x9A64E8, (1 << player) | (d["living"] << 8))]
    mutable = [(0x9A64C0, 0x9A64C4), (0x9B206C, 0x9B2070)]
    flag_cells = []
    for slot in SLOTS:
        offset = slot * FACTION_STRIDE
        flags = 0x96C9E0 + offset
        flag_cells.append(flags)
        fields.extend([(0x946F58 + slot * 0x59C, bytes(1)), integer(flags, 0),
                       integer(flags + 0x207C, d["market_turns"][slot - 1]),
                       integer(flags + 0x2080, d["investments"][slot - 1]),
                       integer(0x96C9F8 + offset + player * 4, int(bool(d["pacts"] & (1 << slot))))])
        mutable.append((flags, flags + 4))
    machine = checkpoint(oracle, VICTORY, fields, mutable, [1], {})
    return {"victory_type": machine.i32(0x9B206C), "game_state": machine.i32(0x9A64C0),
            "faction_flags": [machine.i32(address) for address in flag_cells]}


def score(oracle, d):
    # The caller supplies one earned score component. The executable totals
    # all nine entries, applies the world adjustment, and writes the score.
    offset = FACTION_STRIDE * d["faction"]
    rules = sum(bit for key, bit in RULE_FLAGS.items() if d[key])
    score_addr = 0x96EA7C + offset
    components, total = 0x700000, 0x700100
    stack = bytearray(0x1000)
    struct.pack_into("<i", stack, FRAME - STACK - 4, offset)
    struct.pack_into("<i", stack, FRAME - STACK + 12, total)
    fixture = [(STACK, stack), (components, struct.pack("<9i", d["points"], *([0] * 8))),
               integer(total, 0), integer(score_addr, -1), integer(0x94A2B8, d["native_life"]),
               integer(0x9A64C0, d["scenario"] * 0x10 | d["cheated"] * 0x20), integer(0x9A649C, rules)]
    mutable = [(components, components + 36), (total, total + 4), (score_addr, score_addr + 4)]
    machine = Blocks(oracle.image, [SCORE[1:]], fixture, mutable)
    machine.run(*SCORE[1:], {"ebp": FRAME, "esp": FRAME - 256, "ebx": components})
    stored = machine.i32(score_addr)
    fields = [integer(0x96C9E8 + offset, d["difficulty"]), integer(0x9A649C, rules)]
    rating = oracle.execute(ALGORITHM, (d["faction"], stored), fields, function=RATING)
    return {"components": list(struct.unpack("<9i", machine.read(components, 36))),
            "total": machine.i32(total), "faction_score": stored, "rating": rating}


def observe(oracle, d):
    op = d["operation"]
    if op in ("event_clock", "event_draw"):
        return random_events.observe(oracle, d)
    if op == "rating":
        mask = sum(bit for key, bit in RULE_FLAGS.items() if d[key])
        fields = [integer(0x96C9E8 + FACTION_STRIDE * d["faction"], d["difficulty"]), integer(0x9A649C, mask)]
        return {"rating": oracle.execute(ALGORITHM, (d["faction"], d["points"]), fields, function=RATING)}
    if op == "transcending":
        fields = [integer(0x9A6590, d["voice_site"]), integer(0x9A64CC, len(d["bases"]))]
        for i, row in enumerate(d["bases"]):
            base = BASES + i * BASE_STRIDE
            fields.extend([(base + 4, bytes([row["owner"]])), integer(base + 0x50, row["production"])])
        return {"ascending": oracle.execute(ALGORITHM, (), fields, function=ASCENDING),
                "transcending": [oracle.execute(ALGORITHM, (slot,), fields, function=TRANSCENDING) for slot in SLOTS]}
    return {"calendar": calendar, "market": market, "ballot": ballot, "victory": victory, "score": score}[op](oracle, d)


if __name__ == "__main__":
    functions = (CALENDAR, YEAR, RATING, SCORE, MARKET, FUNCTION, *DEPENDENCIES, BALLOT, VICTORY, ASCENDING, TRANSCENDING)
    functions = tuple(dict.fromkeys((*functions, *random_events.FUNCTIONS)))
    sources = [Path(m.__file__) for m in (blocks, pricing_original, random_events)]
    raise SystemExit(run_contract(__file__, ALGORITHM, validate_input, observe, functions, sources))
