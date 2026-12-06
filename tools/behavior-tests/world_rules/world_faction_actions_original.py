"""Observe original probe quotations, probe odds text and Council and score helpers."""

import struct

from original import FACTION_STRIDE, IMAGE_BASE, OriginalOracle, ProbeError, _integer
from protocol import ProtocolError, _fields
from world_rules.trace_runner import run

ODDS = "world.probe_success.v1"
COST = "world.base_mind_control_cost.v1"
VOTES = "world.council_votes.v1"
SCORE_RATING = "score.endgame_rating.v1"
SCENARIO_OBJECTIVES = "score.scenario_objective_count.v1"
FUNCTIONS = {SCORE_RATING: ("get_rating", 0x005ABFF0, 0x005AC051),
             SCENARIO_OBJECTIVES: ("num_objectives", 0x005AC110, 0x005AC599),
             ODDS: ("success_rates", 0x59EEE0, 0x59F11E),
             COST: ("mind_control", 0x59EA80, 0x59EE42),
             VOTES: ("council_votes", 0x52AD30, 0x52AE19)}
FACILITY = (0x50BA00, 0x50BA27)
COST_DEPS = (FACILITY, (0x421670, 0x4216E9), (0x644F3A, 0x644F45), (0x4F8090, 0x4F80CB),
             (0x5BFE90, 0x5BFF9E), (0x5B8E10, 0x5B8E36), (0x5B9580, 0x5B9BB8),
             (0x5BF1F0, 0x5BF310))
ODDS_DEPS = (FACILITY, (0x64FC88, 0x64FD11), (0x645470, 0x645550), (0x625EC0, 0x625F1A))
HQ = {"absent": None, "target": (2, 2), "near": (3, 3), "far": (18, 8), "seam": (30, 2)}
FACILITIES = {"creche": 2, "genejack": 22, "punishment": 23}
BASES = 0x97D040


def validate_schema(data, integers=(), flags=(), choices=None, extra=()):
    choices = choices or {}
    _fields(data, {*(name for name, _, _ in integers), *flags, *choices, *extra})
    for name, low, high in integers:
        _integer(data[name], low, high, name)
    for name in flags:
        if type(data[name]) is not bool:
            raise ProtocolError(f"{name} must be a boolean")
    for name, options in choices.items():
        if type(data[name]) is not str or data[name] not in options:
            raise ProtocolError(f"unknown {name}")


def validate_case(case):
    d = case["input"]
    if case["algorithm"] == ODDS:
        validate_schema(d, (("morale", 0, 6), ("difficulty", -1, 3), ("probe_rating", -4, 4),
                            ("target_faction", 1, 7)), ("enhanced", "hunter_seeker"),
                        {"base": ("absent", "ordinary", "covert_ops")})
    elif case["algorithm"] == COST:
        validate_schema(d, (("population", 1, 127), ("energy", 0, 100000), ("prior_control", 0, 127),
                            ("difficulty", 0, 5)), ("human_attacker", "former_owner", "stapled", "pact"),
                        {"hq": HQ, "state": ("normal", "riots", "golden_age"),
                         "grievance": ("none", "revenge", "atrocity"),
                         "garrison": ("empty", "combat", "encrypted_combat", "encrypted_former")},
                        ("facilities",))
        items = d["facilities"]
        if (not isinstance(items, list) or not all(type(v) is str and v in FACILITIES for v in items)
                or len(set(items)) != len(items)):
            raise ProtocolError("expected distinct supported facilities")
    elif case["algorithm"] == VOTES:
        validate_schema(d, (("faction", 1, 7), ("vote_bonus", -1, 4), ("guild_base", -1, 15),
                            ("immortality_base", -1, 15)), ("alien", "expansion"), extra=("bases",))
        if not isinstance(d["bases"], list) or len(d["bases"]) > 16:
            raise ProtocolError("expected at most sixteen bases")
        for base in d["bases"]:
            validate_schema(base, (("owner", 1, 7), ("population", 1, 127)))
        if any(d[k] >= len(d["bases"]) for k in ("guild_base", "immortality_base")):
            raise ProtocolError("project must reference an existing base or -1")
    elif case["algorithm"] == SCORE_RATING:
        validate_schema(d, (("faction_id", 1, 7), ("difficulty", 0, 5), ("score_points", 0, 1000000)),
                        ("intense_rivalry",))
    elif case["algorithm"] == SCENARIO_OBJECTIVES:
        validate_scenario_objectives(d)
    else:
        raise ProtocolError("unsupported faction helper")


def validate_scenario_objectives(d):
    validate_schema(d, (("faction_id", 1, 7), ("energy_credits", 0, 1000000)),
                    ("alive", "all_bases", "count_population", "count_credits"), extra=("bases", "vehicles"))
    for name in ("bases", "vehicles"):
        if not isinstance(d[name], list) or len(d[name]) > 4:
            raise ProtocolError(f"{name} must contain at most four records")
        integers = [("owner", 0, 7)]
        if name == "bases":
            integers.append(("population", 1, 127))
        for row in d[name]:
            validate_schema(row, integers, ("objective",))


def word(address, value):
    return address, struct.pack("<i", value)


def original_range(oracle, address, length):
    offset = address - IMAGE_BASE
    return address, oracle.image[offset:offset + length]


def vote_fixture(d):
    base_rows = bytearray(308 * len(d["bases"]))
    for index, base in enumerate(d["bases"]):
        base_rows[index * 308 + 4] = base["owner"]
        base_rows[index * 308 + 6] = base["population"]
    faction_offset = 1436 * d["faction"]
    return ([word(0x9A6488, int(d["expansion"])), word(0x9A64CC, len(d["bases"])),
             word(0x9A6524, d["guild_base"]), word(0x9A657C, d["immortality_base"]),
             word(0x946F58 + faction_offset, 0x80 if d["alien"] else 0),
             word(0x946F5C + faction_offset, int(d["vote_bonus"] != -1)),
             word(0x946F60 + faction_offset, 11), word(0x946F80 + faction_offset, d["vote_bonus"])]
            + ([(BASES, bytes(base_rows))] if base_rows else []))


def observe_odds(oracle, d):
    # Slot 1 is the same parser string slot used by original probe quote dialogs.
    work, slot = 0x9B86A0, 0x9BB5E8 + 256
    gender, plural = 0x9BB5C0 + 4, 0x9BB570 + 4
    scratch = [(work, bytes(32)), (slot, bytes(32)), word(gender, -1), word(plural, -1)]
    ranges = [(address, address + len(contents)) for address, contents in scratch]
    fixture = scratch + [
        word(0x945B30, int(d["enhanced"])), word(0x945B34, d["target_faction"]),
        word(0x945B38, int(d["hunter_seeker"])),
        word(0x96CC78 + FACTION_STRIDE * d["target_faction"], d["probe_rating"]),
        (BASES + 140 + 4, bytes([4 if d["base"] == "covert_ops" else 0])),
        original_range(oracle, 0x6902B8, 24), word(0x9BBFEC, 0), word(0x9BBFF0, 0),
    ]
    args = (1, d["morale"], d["difficulty"], -1 if d["base"] == "absent" else 0)
    value, (scratch_text, slot_text, gender_bytes, plural_bytes) = oracle.execute(
        ODDS, args, fixture, function=FUNCTIONS[ODDS], dependencies=ODDS_DEPS,
        mutable=ranges, readback=ranges, allow_argument_writes=True)
    if slot_text != scratch_text or b"\0" not in slot_text:
        raise ProbeError("incomplete probe dialog text transfer")
    return {"returned": value, "dialog_odds": slot_text.split(b"\0", 1)[0].decode("ascii"),
            "parse_gender": int.from_bytes(gender_bytes, "little", signed=True),
            "parse_plural": int.from_bytes(plural_bytes, "little", signed=True)}


def cost_fixture(oracle, d):
    # The target is faction 2's base in slot 0. Actor is faction 1.
    hq = HQ[d["hq"]]
    other_base = hq is not None and d["hq"] != "target"
    bases = bytearray(308 * (1 + other_base))
    struct.pack_into("<hhBBBBB", bases, 0, 2, 2, 2, 1 if d["former_owner"] else 2,
                     d["population"], 0, int(d["stapled"]))
    struct.pack_into("<I", bases, 48, {"normal": 0, "riots": 2, "golden_age": 4}[d["state"]])
    for name in d["facilities"]:
        facility = FACILITIES[name]
        bases[140 + facility // 8] |= 1 << (facility % 8)
    if other_base:
        struct.pack_into("<hhBBB", bases, 308, *hq, 2, 2, 1)
    if hq is not None:
        bases[308 * other_base + 140] |= 2
    garrison = d["garrison"]
    vehicles = int(garrison != "empty")
    # Only the target square's items field is read. The board is 32 by 16.
    square = 0x9F0000 + (2 * 16 + 1) * 44
    source, target = FACTION_STRIDE, 2 * FACTION_STRIDE
    fixture = list(OriginalOracle.map_fixture({"width": 32})) + [
        (BASES, bytes(bases)), word(0x9A64CC, len(bases) // 308), word(0x949874, 16),
        word(0x94A30C, 0x9F0000), word(square + 8, 1 | (2 if vehicles else 0)),
        word(0x9A64C8, vehicles), word(0x93F660, 0), word(0x96CBBC + source, d["prior_control"]),
        word(0x96EA60 + target, 0), word(0x96CC00 + target, d["energy"]),
        word(0x9A64E8, 4 | (2 if d["human_attacker"] else 0)), word(0x96C9E8 + target, d["difficulty"]),
        word(0x96C9F8 + source + 2 * 4, int(d["pact"])),
        word(0x96C9F8 + target + 4, {"none": 0, "revenge": 32, "atrocity": 0x40000}[d["grievance"]]),
    ]
    if vehicles:
        vehicle = bytearray(52)
        struct.pack_into("<hh", vehicle, 0, 2, 2)
        vehicle[14] = 2
        struct.pack_into("<hh", vehicle, 48, -1, -1)
        fixture.extend([(0x952828, bytes(vehicle)),
                        word(0x9AB888, 0x1000 if garrison.startswith("encrypted") else 0),
                        (0x9AB892, bytes([9 if garrison == "encrypted_former" else 1]))])
        # Permit just the two selected mode entries of the original stack-check switch.
        fixture.extend(original_range(oracle, 0x5B9BB8 + 4 * mode, 4) for mode in (2, 6))
    return fixture


def observe_score_rating(oracle, data):
    faction = data["faction_id"]
    fixture = ((0x0096C9E8 + FACTION_STRIDE * faction, struct.pack("<i", data["difficulty"])),
               (0x009A649C, bytes((0x40 if data["intense_rivalry"] else 0,))))
    result = oracle.execute(SCORE_RATING, (faction, data["score_points"]), fixture,
                            function=FUNCTIONS[SCORE_RATING])
    return {"rating_percent": result}


def observe_scenario_objectives(oracle, data):
    faction = data["faction_id"]
    state = ((0x20000000 if data["count_population"] else 0)
             | (0x80000000 if data["count_credits"] else 0))
    fixture = [(0x009A64E9, bytes((0xFE if data["alive"] else 0xFE & ~(1 << faction),))),
               (0x009A64C0, struct.pack("<I", state)),
               (0x009A649C, struct.pack("<I", 0x20000000 if data["all_bases"] else 0)),
               (0x0096EA64 + faction * FACTION_STRIDE, bytes(4)),
               (0x0096CC00 + faction * FACTION_STRIDE, struct.pack("<i", data["energy_credits"])),
               (0x00949870, struct.pack("<i", 16)),
               (0x009A64C8, struct.pack("<i", len(data["vehicles"]))),
               (0x009A64CC, struct.pack("<i", len(data["bases"])))]
    for slot, vehicle in enumerate(data["vehicles"]):
        address = 0x00952828 + slot * 52
        fixture.extend(((address + 14, bytes((vehicle["owner"],))),
                        (address + 8, bytes((0x20 if vehicle["objective"] else 0,)))))
    for slot, base in enumerate(data["bases"]):
        address = 0x0097D040 + slot * 308
        fixture.extend(((address + 4, bytes((base["owner"],))),
                        (address + 6, bytes((base["population"],))),
                        (address + 52, struct.pack("<I", 0x8000 if base["objective"] else 0))))
    result = oracle.execute(SCENARIO_OBJECTIVES, (faction, 0), fixture,
                            function=FUNCTIONS[SCENARIO_OBJECTIVES], allow_argument_writes=True)
    return {"objective_count": result}


def observe(oracle, case):
    d, algorithm = case["input"], case["algorithm"]
    if algorithm == ODDS:
        return observe_odds(oracle, d)
    if algorithm == SCORE_RATING:
        return observe_score_rating(oracle, d)
    if algorithm == SCENARIO_OBJECTIVES:
        return observe_scenario_objectives(oracle, d)
    if algorithm == COST:
        result = oracle.execute(COST, (0, 1, 0), cost_fixture(oracle, d), function=FUNCTIONS[COST],
                                dependencies=COST_DEPS, allow_argument_writes=True)
        return {"energy_quote": result}
    return {"votes": oracle.execute(VOTES, (d["faction"],), vote_fixture(d), function=FUNCTIONS[VOTES])}


if __name__ == "__main__":
    raise SystemExit(run(__file__, FUNCTIONS, validate_case, observe))
