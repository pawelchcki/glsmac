"""Value synthetic technologies and run the original research chooser on bounded human and computer slots."""

import struct

from combat.trace_runner import run_adapter
from original import (
    EXPANSION_ENABLED, FACTION_STRIDE, FUNCTIONS, HUMAN_FACTIONS, TECH_AVAILABLE, TECH_OWNERS,
    TECH_PREREQUISITE, TECH_STRIDE, TECH_TABLE, _integer,
)
from protocol import ProtocolError, _fields


ALGORITHM = "technology.ai_valuation_and_selection.v1"
VALUATION = ("tech_val", 0x005BCBE0, 0x005BDC05)
CHOOSER = ("tech_ai", 0x005BDC10, 0x005BDD64)
COMPONENTS = (
    ("tech_colonize", 0x005BDDF0, 0x005BDE11),
    ("tech_tech", 0x005BDD90, 0x005BDDB1),
    ("tech_infra", 0x005BDDC0, 0x005BDDE1),
    ("tech_mil", 0x005BDD70, 0x005BDD8E),
)
VALUE_HELPERS = (
    ("popcount", 0x0050BA30, 0x0050BA4E),
    ("tech_recurse", 0x005B9F90, 0x005B9FE0),
    FUNCTIONS[TECH_PREREQUISITE],
    ("climactic_battle", 0x00539E40, 0x00539EE4),
    ("diplomatic victory rule check", 0x00539D40, 0x00539D55),
)
SELECTION_HELPERS = (FUNCTIONS[TECH_AVAILABLE], ("game_random", 0x00625810, 0x0062584F))
RNG = 0x009BB568
FACTION = 0x0096C9E0
RULES = 0x009A649C
# Each field is the prerequisite technology of an entry consulted in this fixture.
SYNTHETIC_UNLOCKS = {0x9A4FFC: 63, 0x9A502C: 88, 0x9A5C2C: 32}
FACILITY_PREREQUISITES = (0x9A4DEC, 0x9A4E1C, 0x9A4FFC, 0x9A502C, 0x9A514C,
                          0x9A517C, 0x9A5B6C, 0x9A5C2C, 0x9A5E9C)


def vector(values, name, maximum):
    if not isinstance(values, list) or len(values) != 4:
        raise ProtocolError(f"{name} must have four entries")
    for value in values:
        _integer(value, 0, maximum, name)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported technology contract")
    values = case["input"]
    common = {"mode", "faction", "priorities", "blind"}
    if isinstance(values, dict) and values.get("mode") in ("select", "select-computer"):
        _fields(values, common | {"seed", "choices", "expansion", "former_tech"})
        _integer(values["seed"], 0, 0xFFFFFFFF, "seed")
        _integer(values["former_tech"], -1, 88, "former_tech")
        if type(values["expansion"]) is not bool:
            raise ProtocolError("expansion must be boolean")
        choices = values["choices"]
        if not isinstance(choices, list) or len(choices) > 4:
            raise ProtocolError("at most four selection rows are supported")
        ids = set()
        for row in choices:
            _fields(row, {"id", "weights", "owned"})
            _integer(row["id"], 0, 88, "tech id")
            vector(row["weights"], "weights", 8)
            if row["id"] in ids or type(row["owned"]) is not bool:
                raise ProtocolError("selection rows require unique ids and boolean ownership")
            ids.add(row["id"])
        if values["mode"] == "select-computer":
            if ids - {0, 10, 79, 87} or any(any(row["weights"]) for row in choices):
                raise ProtocolError("computer selection requires the zero-weight tie fixture")
            if values["former_tech"] != -1 or values["priorities"] != [0, 0, 0, 0]:
                raise ProtocolError("computer selection requires neutral priorities and no Former prerequisite")
    else:
        _fields(values, common | {"tech", "weights", "human", "owners", "vendettas",
                                  "turn", "tech_flags", "psi_rule", "population_rule", "regional_bases"})
        if values["mode"] != "value" or type(values["human"]) is not bool:
            raise ProtocolError("expected value mode and boolean human")
        for field, low, high in (("tech", 0, 88), ("owners", 0, 254), ("vendettas", 0, 254),
                                 ("regional_bases", 0, 8), ("turn", 1, 400), ("tech_flags", 0, 1),
                                 ("psi_rule", -25, 25), ("population_rule", -3, 3)):
            _integer(values[field], low, high, field)
        if values["owners"] & 1 or values["vendettas"] & 1:
            raise ProtocolError("masks use only playable faction bits")
        vector(values["weights"], "weights", 8)
    _integer(values["faction"], 1, 7, "faction")
    if type(values["blind"]) is not bool:
        raise ProtocolError("blind must be boolean")
    vector(values["priorities"], "priorities", 1)
    return values


def fixture(v):
    faction = v["faction"]
    choosing = v["mode"] != "value"
    human = v["mode"] == "select" if choosing else v["human"]
    owners = bytearray(89)
    table = bytearray(89 * TECH_STRIDE)
    for index in range(89):
        struct.pack_into("<ii", table, index * TECH_STRIDE + 36, -2, -2)
    if choosing:
        for row in v["choices"]:
            owners[row["id"]] = (1 << faction) if row["owned"] else 0
            struct.pack_into("<4i2i", table, row["id"] * TECH_STRIDE + 20,
                             *row["weights"], -1, -1)
    else:
        tech = v["tech"]
        owners[tech] = v["owners"]
        struct.pack_into("<i", table, tech * TECH_STRIDE, v["tech_flags"])
        struct.pack_into("<4i2i", table, tech * TECH_STRIDE + 20, *v["weights"], -1, -1)
    # Zero-initialize the faction, including social engineering and victory timers.
    state = bytearray(FACTION_STRIDE)
    struct.pack_into("<4i", state, 0x96CDC0 - FACTION, *v["priorities"])
    bases = v.get("regional_bases", 0)
    struct.pack_into("<i", state, 0x96DA3C - FACTION, bases)
    if bases:
        state[0x96DB5C - FACTION + 1] = bases
        state[0x96E35C - FACTION + 1] = 7
    for rival in range(1, 8):
        if rival != faction and v.get("vendettas", 0) & (1 << rival):
            struct.pack_into("<i", state, 0x96C9F8 - FACTION + 4 * rival, 0x10)
    rules_offset = faction * 0x59C
    rival_regions = tuple((0x96DB5C + other * FACTION_STRIDE, bytes(128))
                          for other in range(1, 8) if other != faction and bases)
    return rival_regions + (
        (TECH_TABLE, bytes(table)), (TECH_OWNERS, bytes(owners)),
        (FACTION + faction * FACTION_STRIDE, bytes(state)),
        (0x946F40 + rules_offset, struct.pack("<i", v.get("population_rule", 0))),
        (0x946F4C + rules_offset, struct.pack("<i", v.get("psi_rule", 0))),
        (HUMAN_FACTIONS, struct.pack("<I", (1 << faction) if human else 0)),
        (RULES, struct.pack("<I", 0x200 if v["blind"] else 0)),
        (EXPANSION_ENABLED, struct.pack("<i", v.get("expansion", True))),
        (0x9A64D4, struct.pack("<i", v.get("turn", 1))),
        (0x9A6590, struct.pack("<i", -1)),  # no Voice of Planet
        (0x94A2B4, struct.pack("<i", 1)),  # average cloud cover
        (0x94AE60, bytes(26 * 16)),  # no weapon with positive attack
        (0x95280C, struct.pack("<h", -1)), (0x952818, struct.pack("<h", -1)),
        (0x94A56E, struct.pack("<h", -1)),  # foil chassis prerequisite
        (0x9AB8CE, struct.pack("<h", v.get("former_tech", -1))),
        (RNG, struct.pack("<I", v.get("seed", 0))),
    ) + tuple((address, struct.pack("<i", SYNTHETIC_UNLOCKS.get(address, -1)))
              for address in FACILITY_PREREQUISITES)


def observe(oracle, v):
    controls = fixture(v)
    deps = tuple(function[1:] for function in VALUE_HELPERS)
    limits = dict(allow_argument_writes=True, instruction_limit=40_000, timeout_microseconds=1_000_000)
    if v["mode"] != "value":
        rng_range = ((RNG, RNG + 4),)
        deps += (VALUATION[1:],) + tuple(function[1:] for function in SELECTION_HELPERS)
        chosen, (seed,) = oracle.execute(ALGORITHM, (v["faction"],), controls, function=CHOOSER,
                                         dependencies=deps, mutable=rng_range, readback=rng_range,
                                         **limits)
        return {"selected": chosen, "final_seed": struct.unpack("<I", seed)[0]}
    args = (v["tech"], v["faction"])
    result = {"components": [oracle.execute(ALGORITHM, (args[0],), controls, function=function)
                             for function in COMPONENTS]}
    for mode, trade in (("research_value", 0), ("trade_value", 1)):
        result[mode] = oracle.execute(ALGORITHM, args + (trade,), controls, function=VALUATION,
                                      dependencies=deps, **limits)
    return result


if __name__ == "__main__":
    functions = (VALUATION, CHOOSER) + COMPONENTS + VALUE_HELPERS + SELECTION_HELPERS
    raise SystemExit(run_adapter(__file__, ALGORITHM, functions, validate_case, observe))
