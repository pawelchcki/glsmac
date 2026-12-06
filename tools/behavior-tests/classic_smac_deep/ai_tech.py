"""Value synthetic technologies and run the original research chooser on bounded human and computer slots."""

import struct

from ai_mapgen.tech_original import ALGORITHM
from classic_smac.core import (
    FACTIONS as FACTION, FACTION_STRIDE, HUMAN_MASK as HUMAN_FACTIONS, TECH_OWNERS,
    TECH_STRIDE, TECH_TABLE,
)

VALUATION = ("tech_val", 0x5D3F90, 0x5D5015)
CHOOSER = ("tech_ai", 0x5D5020, 0x5D524F)
COMPONENTS = (
    ("tech_colonize", 0x5D52B0, 0x5D52CD),
    ("tech_tech", 0x5D5270, 0x5D528D),
    ("tech_infra", 0x5D5290, 0x5D52AD),
    ("tech_mil", 0x5D5250, 0x5D526A),
)
VALUE_HELPERS = (
    ("popcount", 0x51FC80, 0x51FC9E),
    ("tech_recurse", 0x5D1820, 0x5D186E),
    ("tech_is_preq", 0x5D3F10, 0x5D3F85),
    ("climactic_battle", 0x54EE90, 0x54EF34),
    ("diplomatic victory rule check", 0x54ED80, 0x54ED92),
)
SELECTION_HELPERS = (("has_tech", 0x5D17B0, 0x5D1815), ("game_random", 0x6330F0, 0x63312F))
RNG = 0x9C3974
RULES = 0x959FA4
# Each field is the prerequisite technology of an entry consulted in this fixture.
SYNTHETIC_UNLOCKS = {0x96E8C4: 63, 0x96E8F4: 88, 0x96EF24: 32}
FACILITY_PREREQUISITES = (0x96E6B4, 0x96E6E4, 0x96E8C4, 0x96E8F4, 0x96EA14,
                          0x96EA44, 0x96EE64, 0x96EF24, 0x96F194)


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
    struct.pack_into("<4i", state, 0x95D588 - FACTION, *v["priorities"])
    bases = v.get("regional_bases", 0)
    struct.pack_into("<i", state, 0x95E200 - FACTION, bases)
    if bases:
        state[0x95E320 - FACTION + 1] = bases
        state[0x95EB20 - FACTION + 1] = 7
    for rival in range(1, 8):
        if rival != faction and v.get("vendettas", 0) & (1 << rival):
            struct.pack_into("<i", state, 0x95D1C0 - FACTION + 4 * rival, 0x10)
    rules_offset = faction * 0x59C
    rival_regions = tuple((0x95E320 + other * FACTION_STRIDE, bytes(128))
                          for other in range(1, 8) if other != faction and bases)
    return rival_regions + (
        (TECH_TABLE, bytes(table)), (TECH_OWNERS, bytes(owners)),
        (FACTION + faction * FACTION_STRIDE, bytes(state)),
        (0x95A9B8 + rules_offset, struct.pack("<i", v.get("population_rule", 0))),
        (0x95A9C4 + rules_offset, struct.pack("<i", v.get("psi_rule", 0))),
        (HUMAN_FACTIONS, struct.pack("<I", (1 << faction) if human else 0)),
        (RULES, struct.pack("<I", 0x200 if v["blind"] else 0)),
        (0x959FDC, struct.pack("<i", v.get("turn", 1))),
        (0x95A098, struct.pack("<i", -1)),  # no Voice of Planet
        (0x9B953C, struct.pack("<i", 1)),  # average cloud cover
        (0x9B6FA8, bytes(21 * 16)),  # no weapon with positive attack
        (0x9B6C4C, struct.pack("<h", -1)), (0x9B6C58, struct.pack("<h", -1)),
        (0x9B7336, struct.pack("<h", -1)),  # foil chassis prerequisite
        (0x9B024E, struct.pack("<h", v.get("former_tech", -1))),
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
