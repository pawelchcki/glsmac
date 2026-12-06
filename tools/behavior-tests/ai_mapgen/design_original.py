"""Query the original prototype design component selectors on sparse synthetic rules."""

import struct

from original import EXPANSION_ENABLED, OriginalOracle
from protocol import ProtocolError
from ai_mapgen.runner import boolean, fields, integer, run


WEAPON = "ai.design_weapon_budget.v1"
ARMOR = "ai.design_armor_budget.v1"
CHASSIS = "ai.design_pick_chassis.v1"
REACTOR = "ai.design_best_reactor.v1"
FUNCTIONS = {
    WEAPON: ("weapon_budget", 0x57F0B0, 0x57F142),
    ARMOR: ("armor_budget", 0x57F150, 0x57F1CF),
    CHASSIS: ("pick_chassis", 0x57EFF0, 0x57F0A1),
    REACTOR: ("best_reactor", 0x57EFA0, 0x57EFE2),
}
HAS_TECH = ("has_tech", 0x5B9F20, 0x5B9F89)
# Address, row count, stride, signed 16-bit prerequisite offset.
TABLES = {
    WEAPON: (0x94AE60, 26, 16, 12), ARMOR: (0x94F278, 14, 16, 12),
    CHASSIS: (0x94A330, 9, 144, 142), REACTOR: (0x9527F8, 4, 12, 8),
}
PARAMS = {
    WEAPON: ("budget", "restrict_modes"), ARMOR: ("budget", "expansion"),
    CHASSIS: ("triad", "speed_request"), REACTOR: (),
}
ROW_FIELDS = {
    WEAPON: ("offense", "mode", "cost"), ARMOR: ("defense", "cost"),
    CHASSIS: ("speed", "triad", "range", "missile"), REACTOR: (),
}


def validate_case(case):
    algorithm = case["algorithm"]
    if algorithm not in FUNCTIONS:
        raise ProtocolError("unsupported design selector")
    data = case["input"]
    fields(data, ("faction", "known_techs", "components", *PARAMS[algorithm]))
    integer(data["faction"], 1, 7, "faction")
    techs = data["known_techs"]
    if not isinstance(techs, list) or len(techs) > 89:
        raise ProtocolError("invalid known_techs")
    for tech in techs:
        integer(tech, 0, 88, "known technology")
    if len(set(techs)) != len(techs):
        raise ProtocolError("duplicate known technology")
    if algorithm in (WEAPON, ARMOR):
        integer(data["budget"], -16 if algorithm == WEAPON else 0, 255, "budget")
        flag = "restrict_modes" if algorithm == WEAPON else "expansion"
        boolean(data[flag], flag)
    elif algorithm == CHASSIS:
        integer(data["triad"], -1, 2, "triad")
        integer(data["speed_request"], -2, 255, "speed_request")

    count = TABLES[algorithm][1]
    rows = data["components"]
    if not isinstance(rows, list) or len(rows) > count:
        raise ProtocolError("invalid component rows")
    slots = set()
    for row in rows:
        fields(row, ("slot", "tech", *ROW_FIELDS[algorithm]))
        integer(row["slot"], 0, count - 1, "slot")
        if row["slot"] in slots:
            raise ProtocolError("duplicate component slot")
        slots.add(row["slot"])
        integer(row["tech"], -2, 88, "tech")
        for key in ROW_FIELDS[algorithm]:
            if key == "missile":
                boolean(row[key], key)
            elif key in ("offense", "defense"):
                integer(row[key], -128, 127, key)
            else:
                integer(row[key], 0, 2 if key == "triad" else 255, key)


def record_case(oracle, algorithm, data):
    base, count, stride, prereq = TABLES[algorithm]
    table = bytearray(count * stride)
    for slot in range(count):
        struct.pack_into("<h", table, slot * stride + prereq, -2)
    for row in data["components"]:
        offset = row["slot"] * stride
        struct.pack_into("<h", table, offset + prereq, row["tech"])
        if algorithm == WEAPON:
            struct.pack_into("<bxBB", table, offset + 8, row["offense"], row["mode"], row["cost"])
        elif algorithm == ARMOR:
            struct.pack_into("<bxB", table, offset + 8, row["defense"], row["cost"])
        elif algorithm == CHASSIS:
            struct.pack_into("<BBBxxB", table, offset + 72, row["speed"], row["triad"],
                             row["range"], row["missile"])
    tech_rows = [{"id": t, "owners": 1 << data["faction"] if t in data["known_techs"] else 0,
                  "prerequisites": [-1, -1]}
                 for t in sorted({row["tech"] for row in data["components"] if row["tech"] >= 0})]
    fixture = [(base, bytes(table)), *OriginalOracle.technology_fixture(tech_rows)]
    args = [data["faction"]]
    if algorithm == WEAPON:
        args.extend([data["budget"], data["restrict_modes"]])
    elif algorithm == ARMOR:
        args.append(data["budget"])
        fixture.append((EXPANSION_ENABLED, struct.pack("<i", data["expansion"])))
    elif algorithm == CHASSIS:
        args.extend([data["triad"], data["speed_request"]])
    result = oracle.execute(algorithm, args, fixture, function=FUNCTIONS[algorithm],
                            dependencies=(HAS_TECH[1:],), instruction_limit=6000)
    return {"reactor_level" if algorithm == REACTOR else "slot": result}


if __name__ == "__main__":
    run(__file__, (*FUNCTIONS.values(), HAS_TECH), validate_case, record_case)
