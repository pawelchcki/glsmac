"""Query the original prototype design component selectors on sparse synthetic rules."""

import struct

from classic_smac.core import technology_fixture


WEAPON = "ai.design_weapon_budget.v1"
ARMOR = "ai.design_armor_budget.v1"
CHASSIS = "ai.design_pick_chassis.v1"
REACTOR = "ai.design_best_reactor.v1"
FUNCTIONS = {
    WEAPON: ("weapon_budget", 0x5959C0, 0x595A56),
    ARMOR: ("armor_budget", 0x595A60, 0x595ABF),
    CHASSIS: ("pick_chassis", 0x595910, 0x5959BF),
    REACTOR: ("best_reactor", 0x5958D0, 0x59590E),
}
HAS_TECH = ("has_tech", 0x5D17B0, 0x5D1815)
# Address, row count, stride, signed 16-bit prerequisite offset.
TABLES = {
    WEAPON: (0x9B6FA8, 21, 16, 12), ARMOR: (0x9B6F08, 10, 16, 12),
    CHASSIS: (0x9B70F8, 9, 144, 142), REACTOR: (0x9B6C38, 4, 12, 8),
}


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
    fixture = [(base, bytes(table)), *technology_fixture(tech_rows)]
    args = [data["faction"]]
    if algorithm == WEAPON:
        args.extend([data["budget"], data["restrict_modes"]])
    elif algorithm == ARMOR:
        args.append(data["budget"])
    elif algorithm == CHASSIS:
        args.extend([data["triad"], data["speed_request"]])
    result = oracle.execute(algorithm, args, fixture, function=FUNCTIONS[algorithm],
                            dependencies=(HAS_TECH[1:],), instruction_limit=6000)
    return {"reactor_level" if algorithm == REACTOR else "slot": result}
