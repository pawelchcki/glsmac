"""Measure Classic unit choices, production claims, retool classes, fees and prototype demand."""

import struct

from ai_strategy import production_original as contract
from ai_strategy.production_original import BUILD, CLAIM, MAINT, MAKING, PRIORITIES, WANTS
from classic_smac import combat, core
from classic_smac_ai import production_world
from classic_smac_ai.world import BASE, put, run
from protocol import ProtocolError

ENTRIES = {
    BUILD: production_world.ENTRY,
    CLAIM: 0x50CD90,
    MAKING: 0x4FA010,
    MAINT: 0x50B350,
    WANTS: 0x5D5650,
}


def validate_case(case):
    contract.validate_case(case)
    algorithm, data = case["algorithm"], case["input"]
    if algorithm == MAKING and any(slot > 33 for slot in data["installed"]):
        raise ProtocolError("installed facility outside Classic base facility slots")
    if algorithm == MAINT and (data["facility"] > 33
                               or any(row["facility"] > 33 for row in data["bonuses"])):
        raise ProtocolError("upkeep requires a Classic base facility")
    if algorithm == WANTS and len(data["armor_defenses"]) > 10:
        raise ProtocolError("armor table exceeds ten Classic slots")


def observe(rt, algorithm, d):
    if algorithm == BUILD:
        return production_world.observe(rt, d)
    if algorithm == CLAIM:
        rows = [d["priorities"][name] for name in PRIORITIES]
        put(rt, 0x918744, *(row["item"] for row in rows))
        put(rt, 0x918734, *(row["score"] for row in rows))
        result = rt.cdecl(ENTRIES[CLAIM], d["item"], d["score"], *(int(row["active"]) for row in rows))
        return {"claimed": result}
    if algorithm == MAKING:
        base = BASE + combat.BASE_STRIDE * d["base"]
        bits = bytearray(8)
        for facility in d["installed"]:
            bits[facility // 8] |= 1 << (facility % 8)
        rt.write(base + 140, bytes(bits))
        put(rt, base + 80, d["queued"])
        put(rt, 0x9BA518, d["strictness"])
        result = rt.cdecl(ENTRIES[MAKING], d["item"], d["base"])
        return {"retool_class": struct.unpack("<i", struct.pack("<I", result))[0]}
    if algorithm == MAINT:
        faction = d["faction"]
        rule_faction = faction * combat.FACTION_RULE_STRIDE
        put(rt, 0x95A9D4 + rule_faction, len(d["bonuses"]))
        for index, bonus in enumerate(d["bonuses"]):
            put(rt, 0x95A9D8 + rule_faction + 4 * index, bonus["kind"])
            put(rt, 0x95A9F8 + rule_faction + 4 * index, bonus["facility"])
            put(rt, 0x96E440 + 48 * bonus["facility"], 0, -1)
        put(rt, 0x96E440 + 48 * d["facility"], d["nominal_fee"], d["prerequisite"])
        put(rt, 0x95D1B0 + faction * core.FACTION_STRIDE, d["difficulty"])
        for index, tech in enumerate((-1, 0, 1, 2)):
            rt.write(0x9B6C40 + index * 12, struct.pack("<h", tech))
        techs = sorted({0, 1, 2, d["prerequisite"]} - {-1, -2})
        rows = [{"id": t, "owners": (1 << faction) if t in d["known_techs"] else 0,
                 "prerequisites": [-1, -1]} for t in techs]
        for address, contents in core.technology_fixture(rows):
            rt.write(address, contents)
        return {"energy_credits": rt.cdecl(ENTRIES[MAINT], d["facility"], faction)}

    faction = d["faction"]
    # Omitted alternatives are inactive, including designs in the chooser baseline.
    catalog = combat.PROTOTYPES + 64 * 52 * faction
    rt.write(catalog, bytes(64 * 52))
    for index, row in enumerate((d["design"], *d["alternatives"])):
        address = (catalog + 52 * row["slot"] if index else combat.PROTOTYPES + 52 * d["design_slot"])
        rt.write(address + 36, bytes((index, index, row["armor"])))
        rt.write(address + 42, struct.pack("<b", row["plan"]))
        rt.write(address + 48, struct.pack("<H", row["flags"]))
        rt.write(combat.CHASSIS_TRIAD - 1 + 144 * index, bytes((row["speed"], row["triad"])))
        rt.write(combat.WEAPON_OFFENSE + 16 * index, struct.pack("<bxB", row["offense"], row["mode"]))
    for index, strength in enumerate(d["armor_defenses"]):
        rt.write(combat.ARMOR_DEFENSE + 16 * index, struct.pack("<b", strength))
    put(rt, combat.ENEMY_BEST_WEAPON + core.FACTION_STRIDE * faction, 2)
    put(rt, combat.LAND_PSI_DEFENSE, 1)
    put(rt, combat.LAND_PSI_OFFENSE, 1)
    put(rt, combat.FACTION_PSI + combat.FACTION_RULE_STRIDE * faction, 0)
    put(rt, combat.PROJECT_SLOTS["neural_amplifier"], -1)
    return {"wanted": rt.cdecl(ENTRIES[WANTS], d["design_slot"], faction)}


if __name__ == "__main__":
    run(__file__, ENTRIES, validate_case, observe, setup=production_world.rules,
        extra_sources=(contract.__file__, production_world.__file__, core.__file__, combat.__file__))
