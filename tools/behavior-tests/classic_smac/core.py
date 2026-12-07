"""Classic core map, research and cost probes using synthetic fixture data."""

import struct

import factors_v2 as factors
import original
import research_cost_contract as research
from protocol import ProtocolError
from classic_smac.runtime import IMAGE_BASE, run


COST_FACTOR = ("cost_factor", 0x4F9D60, 0x4F9FDB)
FUNCTIONS = {
    original.VECTOR_DISTANCE: [("vector_dist_2", 0x5BD140, 0x5BD1A8)],
    original.RAW_VECTOR_DISTANCE: [("vector_dist", 0x509FF0, 0x50A024)],
    original.HAS_TECH: [("has_tech", 0x5D17B0, 0x5D1815)],
    original.TECH_CATEGORY: [("tech_category", 0x5D1870, 0x5D18B9)],
    original.TECH_PREREQUISITE: [("tech_is_preq", 0x5D3F10, 0x5D3F85)],
    research.ALGORITHM: [("tech_rate", 0x5D5BE0, 0x5D5E52)],
    original.PROTOTYPE_BASE_COST: [("proto_cost", 0x5BD1E0, 0x5BD489)],
    **{algorithm: [COST_FACTOR] for algorithm in factors.ALGORITHMS},
}
FACTION_STRIDE = 0x20BC
FACTIONS = 0x95D1A8
HUMAN_MASK = 0x959FF0
TECH_TABLE = 0x9B7BA8
TECH_STRIDE = 44
TECH_OWNERS = 0x95A0FC


def word(value):
    return struct.pack("<i", value)


def validate(algorithm, values):
    if algorithm == research.ALGORITHM:
        research.validate_input(values)
    elif algorithm in factors.ALGORITHMS:
        factors.validate_input(algorithm, values)
    elif algorithm in FUNCTIONS:
        original.validate_input(algorithm, values)
        if algorithm == original.PROTOTYPE_BASE_COST:
            if values["weapon_id"] >= 21 or values["armor_id"] >= 10:
                raise ProtocolError("component slot outside Classic weapon or armor table")
    else:
        raise ProtocolError(f"unknown Classic core contract {algorithm}")


def technology_fixture(rows):
    table = bytearray(89 * TECH_STRIDE)
    owners = bytearray(89)
    for index in range(89):
        struct.pack_into("<ii", table, index * TECH_STRIDE + 36, -2, -2)
    for row in rows:
        struct.pack_into("<ii", table, row["id"] * TECH_STRIDE + 36, *row["prerequisites"])
        owners[row["id"]] = row["owners"]
    return ((TECH_TABLE, bytes(table)), (TECH_OWNERS, bytes(owners)))


def research_fixture(values):
    factions = bytearray(8 * FACTION_STRIDE)
    for slot in range(8):
        struct.pack_into("<i", factions, slot * FACTION_STRIDE + 0x3D0, -1)
    slot = values["faction_id"]
    for offset, field in ((8, "difficulty"), (0x2F8, "research_rating"),
                          (0x35C, "research_ranking"), (0x3CC, "target_id"),
                          (0x3D4, "saved_earned_techs")):
        struct.pack_into("<i", factions, slot * FACTION_STRIDE + offset, values[field])
    return ((FACTIONS, bytes(factions)), (HUMAN_MASK, word(1 << slot)),
            (0x959FCC, word(0)), (0x959FDC, word(values["turn"])),
            (0x959FA4, word(0x20 if values["stagnation"] else 0)),
            (0x9BA448, word(values["discovery_rate_percent"])),
            (0x9B8B10, word(values["map_area_sqrt"])),
            (0x95A9C0 + 1436 * slot, word(values["faction_cost_percent"])))


def factor_call(oracle, algorithm, values):
    nutrient = algorithm in (factors.NUTRIENT, factors.CUSTOM_NUTRIENT)
    slot = values["faction_id"]
    if nutrient:
        rule, rating = (0x9BA440, "nutrient_rule_factor"), (0x95D40C, "growth")
    else:
        rule, rating = (0x9BA444, "mineral_rule_factor"), (0x95D418, "industry")
    fixture = [(HUMAN_MASK, word(1 << slot)), (0x9B9528, word(values.get("map_size_level", 99))),
               (rule[0], word(values[rule[1]])),
               (rating[0] + slot * FACTION_STRIDE, word(values[rating[1]]))]
    if not nutrient:
        # The function loads the first rule before selecting the second one.
        fixture.append((0x9BA440, word(10)))
        table = 0x4F9FDC
        fixture.append((table, oracle.image[table - IMAGE_BASE:table - IMAGE_BASE + 48]))
    return {"factor": oracle.execute(algorithm, (slot, int(not nutrient), -1), fixture,
                                     function=COST_FACTOR)}


def probe(oracle, algorithm, v):
    function, = FUNCTIONS[algorithm]
    if algorithm in factors.ALGORITHMS:
        return factor_call(oracle, algorithm, v)
    if algorithm == original.PROTOTYPE_BASE_COST:
        fixture = (
            (0x9B7141 + 144 * v["chassis_id"],
             bytes((v["triad"], 0, 0, v["chassis_cost"], v["missile"]))),
            (0x9B6FB0 + 16 * v["weapon_id"],
             bytes((v["offense"] & 255, 0, v["weapon_mode"], v["weapon_cost"]))),
            (0x9B6F12 + 16 * v["armor_id"], bytes((v["armor_cost"],))),
        )
        args = (v["chassis_id"], v["weapon_id"], v["armor_id"], 0, v["reactor"])
        return {"rows": oracle.execute(algorithm, args, fixture, function=function,
                                       allow_argument_writes=True)}
    if algorithm == research.ALGORITHM:
        result = oracle.execute(algorithm, (v["faction_id"],), research_fixture(v), function=function)
        output = {"science_required": result}
        research.validate_output(output)
        return output
    if algorithm == original.RAW_VECTOR_DISTANCE:
        return {"distance": oracle.execute(algorithm, (v["dx"], v["dy"]), function=function)}
    if algorithm == original.VECTOR_DISTANCE:
        fixture = ((0x9B8AF8, word(v["width"])), (0x6AEF44, word(v["width"] // 2)),
                   (0x9B8B14, bytes((v["flat"],))))
        args = (v["x1"], v["y1"], v["x2"], v["y2"])
        return {"distance": oracle.execute(algorithm, args, fixture, function=function)}
    if algorithm == original.TECH_CATEGORY:
        fixture = ((TECH_TABLE + 20, struct.pack("<iiii", *v["weights"])),)
        return {"category": oracle.execute(algorithm, (0,), fixture, function=function)}
    if algorithm == original.TECH_PREREQUISITE:
        args = (v["ancestor_id"], v["tech_id"], v["max_depth"])
        fixture = technology_fixture(v["technologies"])
        key = "is_prerequisite"
    else:
        args = (v["tech_id"], v["faction_id"])
        rows = [{"id": v["tech_id"], "owners": v["owners"], "prerequisites": v["prerequisites"]}]
        fixture = technology_fixture(rows if 0 <= v["tech_id"] <= 88 else [])
        key = "has_tech"
    result = oracle.execute(algorithm, args, fixture, function=function, instruction_limit=10_000)
    if result not in (0, 1):
        raise ProtocolError("technology predicate returned a non-boolean value")
    return {key: bool(result)}


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate))
