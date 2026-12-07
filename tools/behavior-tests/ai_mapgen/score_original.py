"""Record compute_score for a two-base world with one cached home base."""

import struct

from combat.trace_runner import run_adapter
from original import FACTION_STRIDE, FUNCTIONS, HAS_TECH, TECH_TABLE, TECH_STRIDE, TECH_OWNERS
from protocol import ProtocolError, _fields


ALGORITHM = "faction.score_and_rankings.v1"
SCORE = ("compute_score", 0x5ACBE0, 0x5AD3AD)
DEPS = (("num_objectives", 0x5AC110, 0x5AC599), FUNCTIONS[HAS_TECH],
        ("set_base", 0x4E39D0, 0x4E39F3), ("base_compute (cache hit)", 0x4EC3B0, 0x4EC3E7))

FACTIONS = 0x96C9E0
BASES = 0x97D040
PLAYER_FLAGS = (0, 0x20000, 0x40000, 0x100000)
RELATIONS = {"none": 0, "pact": 1, "submitted": 0x2000001}
OBJECTIVES = {"marked": 0, "population": 0x20000000, "technology": 0x40000000,
              "credits": 0x80000000}
INTEGER_FIELDS = {
    "faction": (1, 7), "home_pop": (1, 127), "rival_pop": (1, 127),
    "turn": (0, 1200), "native_life": (0, 2), "faction_difficulty": (0, 5), "owned_prefix": (0, 89),
    "thoughts": (0, 100), "projects": (0, 32), "commerce": (0, 127),
    "credits": (0, 5000), "threshold": (1, 9999), "objective_weight": (0, 25),
}
SWITCHES = ("cooperative", "ironman", "scenario", "conquest", "marked", "sanctions", "cheated")
COMPONENTS = ("population", "commerce", "technology", "transcendent_thought",
              "projects", "native_life", "objectives_or_ascent", "victory", "reserved")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported score algorithm")
    values = case["input"]
    if values.get("operation") == "rankings":
        return validate_rankings(values)
    if values.get("operation") != "score":
        raise ProtocolError("unknown score operation")
    _fields(values, {"operation", *INTEGER_FIELDS, *SWITCHES, "player_flags", "relations", "objective", "ascent"})
    for key, (low, high) in INTEGER_FIELDS.items():
        if type(values[key]) is not int or not low <= values[key] <= high:
            raise ProtocolError(f"invalid {key}")
    if any(type(values[key]) is not bool for key in SWITCHES):
        raise ProtocolError("invalid score switch")
    for key, options in (("relations", RELATIONS), ("objective", OBJECTIVES),
                         ("ascent", ("none", "home", "rival"))):
        if type(values[key]) is not str or values[key] not in options:
            raise ProtocolError(f"invalid {key}")
    if type(values["player_flags"]) is not int or values["player_flags"] not in PLAYER_FLAGS:
        raise ProtocolError("invalid player_flags")
    return values


def words(*values):
    return struct.pack("<" + "I" * len(values), *(v & 0xFFFFFFFF for v in values))


def observe(oracle, v):
    if v["operation"] == "rankings":
        return observe_rankings(oracle, v)
    actor = v["faction"]
    rival = actor % 7 + 1
    factions = bytearray(8 * FACTION_STRIDE)

    def field(slot, address, value):
        struct.pack_into("<i", factions, slot * FACTION_STRIDE + address - FACTIONS, value)

    field(actor, FACTIONS, v["player_flags"])
    field(actor, 0x96C9E8, v["faction_difficulty"])
    field(actor, 0x96CD48, v["thoughts"])
    field(actor, 0x96CC00, v["credits"])
    field(actor, 0x96DA48, v["home_pop"])
    field(rival, 0x96DA48, v["rival_pop"])
    field(actor, 0x96CAA0, int(v["sanctions"]))
    field(actor, 0x96C9F8 + 4 * rival, RELATIONS[v["relations"]] & 1)
    field(rival, 0x96C9F8 + 4 * actor, RELATIONS[v["relations"]])

    bases = bytearray(2 * 308)
    for i, (owner, pop) in enumerate(((actor, v["home_pop"]), (rival, v["rival_pop"]))):
        bases[308 * i + 4] = owner
        bases[308 * i + 6] = pop
    struct.pack_into("<I", bases, 52, 0x8000 if v["marked"] else 0)
    projects = [-1] * 64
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
        (TECH_OWNERS, owners), (0x9A6514, words(*projects)), (0x9A649C, words(rules)),
        (0x9A64C0, words(state)), (0x9A64C8, words(0, 2)), (0x9A64D4, words(v["turn"])),
        (0x9A64E9, bytes([(1 << actor) | (1 << rival)])), (0x94A2B8, words(v["native_life"])),
        (0x94B4C0, words(v["threshold"], 9999, v["objective_weight"], 375)),
        (0x949870, words(16)), (0x689370, words(1, 0)), (0x90EA10, words(*commerce)),
        (0x90EA30, words(BASES + 308)), (0x9A67DC, words(*([-1] * 9))),
    ]
    for slot in range(1, 8):
        fixture.append((0x946F58 + slot * 0x59C, b"\x00"))
    offset = actor * FACTION_STRIDE
    ranges = ((0x96EA7C + offset, 0x96EA80 + offset),
              (0x96EA84 + offset, 0x96EAAC + offset),
              (0x9A67DC, 0x9A6800), (0x689370, 0x689374), (0x90EA30, 0x90EA34))
    _, raw = oracle.execute(ALGORITHM, (actor, 0, 0, 0), fixture, function=SCORE,
                            dependencies=tuple(fn[1:] for fn in DEPS), mutable=ranges,
                            readback=ranges, allow_argument_writes=True, instruction_limit=30000,
                            timeout_microseconds=1_000_000)
    stored, = struct.unpack("<i", raw[0])
    total, *parts = struct.unpack("<10i", raw[1])
    bonus, *populations = struct.unpack("<9i", raw[2])
    current_base, = struct.unpack("<i", raw[3])
    pointer, = struct.unpack("<I", raw[4])
    if pointer != BASES + current_base * 308 or current_base not in (0, 1):
        raise ProtocolError("invalid selected base after score")
    return {"stored_score": stored, "total": total, "components": dict(zip(COMPONENTS, parts, strict=True)),
            "bonus_pool": bonus, "bonus_population_slots": populations, "selected_base": current_base}


RANKINGS = ("rankings", 0x5AC690, 0x5ACBD6)
RANK_DEPS = (("great_satan (small empire)", 0x539C00, 0x539C83),
             ("climactic_battle", 0x539E40, 0x539EE4),
             ("aah_ooga (diplomatic victory disabled)", 0x539D40, 0x539D55))


def validate_rankings(v):
    _fields(v, {"operation", "population", "unit_counts", "alive", "human", "turn",
                "sort", "objective_only", "tech_owners", "offense"})
    for key, limit in (("population", 4096), ("unit_counts", 255)):
        a = v[key]
        if (not isinstance(a, list) or len(a) != 7
                or any(type(n) is not int or not 0 <= n <= limit for n in a)):
            raise ProtocolError(f"invalid rankings {key}")
    for key in ("alive", "human", "tech_owners"):
        if type(v[key]) is not int or not 0 <= v[key] <= 254 or v[key] & 1:
            raise ProtocolError(f"invalid faction mask {key}")
    if not v["alive"] or v["human"] & ~v["alive"]:
        raise ProtocolError("rankings require living participants and living humans")
    if type(v["turn"]) is not int or v["turn"] not in (0, 999, 1000):
        raise ProtocolError("invalid rankings turn")
    if type(v["offense"]) is not int or v["offense"] not in (-1, 0, 1, 8, 99):
        raise ProtocolError("invalid prototype offense")
    if any(type(v[k]) is not bool for k in ("sort", "objective_only")):
        raise ProtocolError("invalid rankings switch")
    if not v["objective_only"] and v["alive"] != 6:
        raise ProtocolError("ordinary might fixtures require living slots 1 and 2")
    return v


def observe_rankings(oracle, v):
    factions = bytearray(8 * FACTION_STRIDE)
    rank_fields = []
    for slot in range(8):
        offset = FACTION_STRIDE * slot
        rank_fields.append((FACTIONS + offset + 4, FACTIONS + offset + 8))
        struct.pack_into("<i", factions, offset + 4, -2)
        if slot:
            pop = v["population"][slot - 1]
            struct.pack_into("<i", factions, offset + 0x96DA48 - FACTIONS, pop)
            struct.pack_into("<i", factions, offset + 0x96EA64 - FACTIONS, pop)
            factions[offset + 0x96D238 - FACTIONS] = v["unit_counts"][slot - 1]
    designs = bytearray(512 * 52)
    # One selectable predefined design, cost 5, with a matching active custom
    # prototype as the weapon-strength reference. Every other design is inert.
    designs[41] = 5
    struct.pack_into("<h", designs, 50, -1)
    struct.pack_into("<H", designs, 64 * 52 + 48, 5)
    techs = bytearray(89 * TECH_STRIDE)
    struct.pack_into("<4i", techs, 20, 1, 2, 3, 4)
    turn = v["turn"]
    history = 0x9A68AC + 16 * min(turn, 999)
    fixture = [(FACTIONS, bytes(factions)), (0x9AB868, bytes(designs)),
               (TECH_TABLE, bytes(techs)), (TECH_OWNERS, bytes([v["tech_owners"]]) + bytes(88)),
               (0x94AE68, bytes([v["offense"] & 255])),
               (0x9A64E8, bytes([v["human"], v["alive"], 0, 0])),
               (0x9A64D4, words(turn)), (0x9A64C8, words(0, 0)), (0x9A649C, words(0)),
               (0x9A6514, words(*([-1] * 64))), (0x9A64C0, words(0)),
               (0x94B4C0, words(1 if v["objective_only"] else 9999, 9999, 0)),
               (0x949870, words(16)), (history, struct.pack("<8h", *([-3] * 8))),
               (0x945DD8, words(*([0] * 8))), (0x9A64EC, words(*([-2] * 10)))]
    ranges = ((0x945DD8, 0x945DF8), (history, history + 16), (0x9A64EC, 0x9A6514),
              (0x9A64C0, 0x9A64C4), *rank_fields)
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


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, (SCORE, *DEPS, RANKINGS, *RANK_DEPS),
                                 validate_case, observe))
