"""Observe original SMAX tile production for one controlled worker or base square."""

from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import original
from protocol import ProtocolError, _fields
from world_rules.trace_runner import run

ALGORITHM = "world.tile_yields.v1"
TECH_EFFECTS = ("tech_effects", 0x005BAE60, 0x005BAFFB)
BONUS = ("bonus_at", 0x00592030, 0x00592135)
RESOURCES = {
    key.lower(): (label.split()[0], start, end)
    for key, (label, start, end) in original.BASE_RESOURCE_FUNCTIONS.items()
}
FUNCTIONS = {ALGORITHM: [TECH_EFFECTS, BONUS, *RESOURCES.values()]}
DEPENDENCIES = original.BASE_RESOURCE_DEPENDENCIES + ((0x005B9F20, 0x005B9F89),)
TECH_FLAGS = {
    6: 256, 28: 64, 47: 64, 49: 0, 56: 128, 57: 128,
    59: 0, 60: 0, 62: 0, 63: 256, 64: 64, 74: 128,
}
LANDMARKS = {
    "none": 0, "crater": 1, "volcano": 2, "jungle": 4, "uranium": 8,
    "sargasso": 16, "ruins": 32, "dunes": 64, "freshwater": 128, "mesa": 256,
    "canyon": 512, "geothermal": 1024, "ridge": 2048, "borehole-cluster": 4096,
    "nexus": 8192, "unity": 16384, "fossil": 32768,
}
BONUSES = {"none": 0, "nutrient": 0x20000400, "mineral": 0x20020400, "energy": 0x20010400}
COMMON = {"bare": 0, "fungus": 0x20, "base": 1, "monolith": 0x2000}
LAND = COMMON | {
    "road": 4, "farm": 0x8000, "mine": 0x10, "road-mine": 0x14,
    "farm-mine": 0x8010, "road-farm-mine": 0x8014, "solar": 0x40,
    "farm-solar": 0x8040, "forest": 0x200000, "farm-soil": 0x88000,
    "farm-condenser": 0x408000, "farm-soil-condenser": 0x488000,
    "borehole": 0x1000000, "mirror": 0x800000,
}
SEA = COMMON | {"kelp": 0x8000, "platform": 0x10, "tidal": 0x40,
                "kelp-platform": 0x8010, "kelp-tidal": 0x8040}
FACILITIES = {"none": (), "hq": (1,), "tanks": (3,), "hq-tanks": (1, 3),
              "forest": (13, 14), "sea": (36, 37, 38)}
TILE_BUFFER = 0x009F0000
BASE_ZERO = 0x0097D040
REDUCTION = 0x0090E998
SCRATCH = ((REDUCTION, REDUCTION + 4), (original.BASE_RESOURCE_CACHE, original.BASE_RESOURCE_CACHE + 4))
TARGET = (4, 4)
MIRROR_NEIGHBORS = ((6, 4), (5, 5), (4, 6))


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported tile yield contract")
    data = case["input"]
    _fields(data, {"altitude", "rainfall", "rockiness", "surface", "bonus", "river",
                   "landmark", "landmark_code", "landmark_disabled", "techs", "planet",
                   "economy", "facilities", "mirror_neighbors", "manifold_project"})
    for field, low, high in (("altitude", 0, 7), ("rainfall", 0, 2), ("rockiness", 0, 2),
                             ("landmark_code", 0, 20), ("planet", -4, 4), ("economy", -3, 5),
                             ("mirror_neighbors", 0, len(MIRROR_NEIGHBORS))):
        original._integer(data[field], low, high, field)
    for field in ("landmark_disabled", "manifold_project", "river"):
        if type(data[field]) is not bool:
            raise ProtocolError(f"{field} must be a boolean")
    sea = data["altitude"] < 3
    for field, allowed in (("surface", SEA if sea else LAND), ("landmark", LANDMARKS),
                           ("bonus", BONUSES), ("facilities", FACILITIES)):
        if not isinstance(data[field], str) or data[field] not in allowed:
            raise ProtocolError(f"unsupported {field}")
    if sea and (data["rainfall"] or data["rockiness"] or data["river"]):
        raise ProtocolError("ocean fixtures require zero rainfall and rockiness and no river")
    if data["mirror_neighbors"] and data["surface"] not in ("solar", "farm-solar"):
        raise ProtocolError("mirror neighbors require a land solar collector")
    techs = data["techs"]
    if not isinstance(techs, list) or any(type(t) is not int or t not in TECH_FLAGS for t in techs):
        raise ProtocolError("unsupported technology list")
    if sorted(set(techs)) != techs:
        raise ProtocolError("technology ids must be unique and ascending")


def pack_int(*values):
    return struct.pack("<" + "i" * len(values), *values)


def tile_offset(x, y):
    return (y * 4 + x // 2) * 44


def fixture(data, image):
    faction_id = 1
    base_square = data["surface"] == "base"
    base_x, base_y = TARGET if base_square else (2, 4)
    tiles = bytearray(32 * 44)
    city_tile = tile_offset(base_x, base_y)
    tiles[city_tile] = 3 << 5
    tiles[city_tile + 2] = faction_id
    struct.pack_into("<I", tiles, city_tile + 8, 1)
    pos = tile_offset(*TARGET)
    tiles[pos] = data["altitude"] << 5 | data["rainfall"] << 3
    tiles[pos + 2] = faction_id if base_square else 0xff
    tiles[pos + 5] = data["rockiness"] << 6
    tiles[pos + 7] = faction_id
    surfaces = SEA if data["altitude"] < 3 else LAND
    items = surfaces[data["surface"]] | BONUSES[data["bonus"]] | (0x80 if data["river"] else 0)
    landmark = LANDMARKS[data["landmark"]] | data["landmark_code"] << 24
    if data["landmark_disabled"]:
        landmark |= 0x80000000
    struct.pack_into("<II", tiles, pos + 8, items, landmark)
    for x, y in MIRROR_NEIGHBORS[:data["mirror_neighbors"]]:
        offset = tile_offset(x, y)
        tiles[offset] = 3 << 5
        tiles[offset + 7] = faction_id
        struct.pack_into("<I", tiles, offset + 8, LAND["mirror"])
    base = bytearray(308)
    struct.pack_into("<hh", base, 0, base_x, base_y)
    base[4] = faction_id
    base[6] = 1
    for facility in FACILITIES[data["facilities"]]:
        base[140 + facility // 8] |= 1 << (facility % 8)

    rows = [{"id": t, "owners": 1 << faction_id if t in data["techs"] else 0,
             "prerequisites": [-1, -1]} for t in TECH_FLAGS]
    (table_addr, raw_table), owners = original.OriginalOracle.technology_fixture(rows)
    table = bytearray(raw_table)
    for tech, flags in TECH_FLAGS.items():
        struct.pack_into("<I", table, tech * original.TECH_STRIDE, flags)

    faction = faction_id * original.FACTION_STRIDE
    definition = faction_id * 1436
    fields = {
        original.MAP_HALF_WIDTH: pack_int(4), original.MAP_WIDTH: pack_int(8, 8),
        original.MAP_FLAGS: pack_int(1), 0x00949878: pack_int(0),
        0x0094A30C: pack_int(TILE_BUFFER), TILE_BUFFER: bytes(tiles),
        BASE_ZERO: bytes(base), 0x0090EA30: pack_int(BASE_ZERO),
        0x00946F54 + definition: pack_int(0, 0, 0),  # commerce, faction flags, bonus count
        0x0096CC2C + faction: pack_int(data["economy"]), 0x0096CC48 + faction: pack_int(data["planet"]),
        0x0096DA3C + faction: pack_int(1),  # faction has one base
        0x0096CCE4 + faction: pack_int(0), 0x0096CCF4 + faction: bytes(16),
        original.EXPANSION_ENABLED: pack_int(1), table_addr: bytes(table), owners[0]: owners[1],
        0x00949784: pack_int(49, 60, 59), 0x009497DC: pack_int(62),
        0x0094975C: pack_int(1, -1),  # roadless mine increment limit, mine nutrient modifier
        0x009A6598: pack_int(0 if data["manifold_project"] else -1),  # project owner base
        0x009A6520: pack_int(-1), 0x009A6614: pack_int(-1),  # Merchant Exchange, governor
        0x009A680C: pack_int(0), 0x009A6818: pack_int(0), 0x0093A934: pack_int(0),
        REDUCTION: pack_int(0), original.BASE_RESOURCE_CACHE: pack_int(0),
    }
    for i, row in enumerate(((1, 0, 0), (2, 1, 1), (2, 2, 2), (1, 2, 1), (1, 1, 1),
                             (1, 0, 0), (2, 1, 3), (2, 2, 2), (0, 6, 6))):
        fields[0x00945F50 + i * 16] = pack_int(*row)
    # Original read-only neighbor offset tables, available only from the verified PE.
    for address in (0x0066EF50, 0x0066EF74):
        offset = address - original.IMAGE_BASE
        fields[address] = image[offset:offset + 8 * 4]
    return fields


def observe(oracle, case):
    data = case["input"]
    fields = fixture(data, oracle.image)
    faction = original.FACTION_STRIDE  # faction slot one
    changed = ((0x0096CCE4 + faction, 0x0096CCE8 + faction),
               (0x0096CCF4 + faction, 0x0096CD04 + faction))
    # The explicit tech_effects entry scans all 89 rows. Reuse the oracle's bounded
    # technology-table traversal budget for this call and its cdecl/return guards.
    _, update = oracle.execute(original.TECH_PREREQUISITE, (1,), fields.items(), function=TECH_EFFECTS,
                               mutable=changed, readback=changed, allow_argument_writes=True)
    for (address, _), raw in zip(changed, update, strict=True):
        fields[address] = raw
    bonus = oracle.execute(ALGORITHM, (*TARGET, 0), fields.items(), function=BONUS, allow_argument_writes=True)
    output = {"bonus_type": bonus, "fungus_potential": dict(zip(
        RESOURCES, struct.unpack_from("<iii", update[1]), strict=True)), "yields": {}, "reduction": {}}
    for resource, function in RESOURCES.items():
        value, (reduction, energy) = oracle.execute(
            ALGORITHM, (1, 0, *TARGET, 0), fields.items(), function=function,
            dependencies=DEPENDENCIES, mutable=SCRATCH, readback=SCRATCH, allow_argument_writes=True,
        )
        output["yields"][resource] = value
        output["reduction"][resource] = struct.unpack("<i", reduction)[0]
        if resource == "energy":
            output["base_energy_cache"] = struct.unpack("<i", energy)[0]
    return output


if __name__ == "__main__":
    sys.exit(run(__file__, FUNCTIONS, validate_case, observe))
