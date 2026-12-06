"""Execute Classic's base-square, worked-tile, and single-Former helpers."""

import struct

from economy import worker_resources_contract as land_worker
from original import BASE_SQUARE_RESOURCES, _integer, validate_input
from protocol import ProtocolError, _fields
from classic_smac.runtime import IMAGE_BASE, run

BASE = BASE_SQUARE_RESOURCES
WORKER = "classic.worker_tile_yields.v1"
FORMER = "world.former_work_estimate.v1"
YIELDS = {
    "NUTRIENTS": ("crop_yield", 0x4FC6C0, 0x4FCAAF),
    "MINERALS": ("mine_yield", 0x4FCAB0, 0x4FCDDF),
    "ENERGY": ("energy_yield", 0x4FCDE0, 0x4FD369),
}
ESTIMATE = ("action_terraform (estimate)", 0x4DF990, 0x4DFE2B)
CONTRIBUTION = ("contribution", 0x4DF8E0, 0x4DF986)
BONUS = ("bonus_at", 0x5A9460, 0x5A9564)
FACILITY = (0x51FC50, 0x51FC76)
HAS_TECH = (0x5D17B0, 0x5D1815)
HAS_ABILITY = (0x5D6310, 0x5D6330)
MOVEMENT = ((0x5D9530, 0x5D9730), (0x5D9400, 0x5D9527), (0x5D8F50, 0x5D91BF))
FUNCTIONS = {BASE: list(YIELDS.values()), land_worker.ALGORITHM: list(YIELDS.values()),
             WORKER: [BONUS, *YIELDS.values()],
             FORMER: [ESTIMATE, CONTRIBUTION]}
MAP_POINTER = 0x9B9594
HALF_WIDTH = 0x6AEF44
TILE_BUFFER = 0x9F0000
BASE_TABLE = 0x96F1B0
BASE_STRIDE = 304
FACTION_STRIDE = 0x20BC
TILE_SIZE = 44
TERRAFORMING_UNIT = 15  # Classic stock weapon/component slot.
REDUCTION = 0x918634
ENERGY_CACHE = 0x9186AC
SCRATCH = ((REDUCTION, REDUCTION + 4), (ENERGY_CACHE, ENERGY_CACHE + 4))
SWITCH_TABLE = 0x4E05F4
BONUSES = {"none": 0, "nutrient": 0x20000400, "mineral": 0x20020400, "energy": 0x20010400}
COMMON = {"bare": 0, "fungus": 0x20, "monolith": 0x2000}
LAND = COMMON | {"farm": 0x8000, "mine": 0x10, "road-mine": 0x14, "forest": 0x200000,
                 "farm-solar": 0x8040, "soil": 0x88000, "condenser": 0x408000, "borehole": 0x1000000}
SEA = COMMON | {"kelp": 0x8000, "platform": 0x10, "tidal": 0x40, "kelp-platform": 0x8010,
                "kelp-tidal": 0x8040}
ITEMS = {"road": 4, "fungus": 0x20, "river": 0x80, "farm": 0x8000, "forest": 0x200000}


def integers(*values):
    return struct.pack("<" + "i" * len(values), *values)


def validate(algorithm, data):
    if algorithm == BASE:
        validate_input(algorithm, data)
        return
    if algorithm == land_worker.ALGORITHM:
        land_worker.validate_input(data)
        return
    if algorithm == WORKER:
        _fields(data, {"altitude", "rainfall", "rockiness", "surface", "bonus", "river",
                       "planet", "fungus_potential", "lift_caps"})
        for key, low, high in (("altitude", 0, 7), ("rainfall", 0, 2), ("rockiness", 0, 2),
                               ("planet", -4, 4)):
            _integer(data[key], low, high, key)
        surface = SEA if data["altitude"] < 3 else LAND
        if type(data["surface"]) is not str or data["surface"] not in surface:
            raise ProtocolError("unsupported surface for this altitude")
        if type(data["bonus"]) is not str or data["bonus"] not in BONUSES:
            raise ProtocolError("unsupported bonus")
        if surface is SEA and (data["rainfall"] or data["rockiness"] or data["river"]):
            raise ProtocolError("sea fixture requires zero rainfall and rockiness and no river")
        if type(data["fungus_potential"]) is not list or len(data["fungus_potential"]) != 3:
            raise ProtocolError("expected three fungus resource ratings")
        for value in data["fungus_potential"]:
            _integer(value, 0, 9, "fungus potential")
        flags = ("river", "lift_caps")
    elif algorithm == FORMER:
        flags = ("super_former", "fungicidal", "weather_paradigm", "xenoempathy_dome")
        _fields(data, {"action", "altitude", "rockiness", "items", "rule_turns",
                       "advanced_rule_turns", "work_done", "moves_spent", *flags})
        for key, high in (("action", 18), ("altitude", 7), ("rockiness", 2),
                          ("work_done", 255), ("moves_spent", 3)):
            _integer(data[key], 0, high, key)
        for key in ("rule_turns", "advanced_rule_turns"):
            _integer(data[key], 1, 32, key)
        items = data["items"]
        if (type(items) is not list or any(type(v) is not str or v not in ITEMS for v in items)
                or len(set(items)) != len(items)):
            raise ProtocolError("items must be distinct supported tile flags")
    else:
        raise ProtocolError("unknown Classic tile contract")
    for key in flags:
        if type(data[key]) is not bool:
            raise ProtocolError(f"{key} must be a boolean")


def resource_fixture(algorithm, data, image):
    if algorithm == BASE:
        faction, base_id = data["faction_id"], data["base_id"]
        x, y = data["x"], data["y"]
        altitude = 3 if data["land"] else 1
        size, bits = 4, 1
        base_x, base_y = x, y
    elif algorithm == land_worker.ALGORITHM:
        faction, base_id, x, y = data["faction_id"], 0, data["x"], data["y"]
        base_x = base_y = 2 if x == 0 else 0
        size, altitude, bits = 4, 3, land_worker.IMPROVEMENTS[data["improvement"]]
    else:
        faction, base_id, x, y = 1, 0, 4, 4
        base_x, base_y = 2, 4
        size, altitude = 8, data["altitude"]
        surfaces = SEA if altitude < 3 else LAND
        bits = surfaces[data["surface"]] | BONUSES[data["bonus"]]
    tiles = bytearray(TILE_SIZE * size * size // 2)
    city = TILE_SIZE * (base_y * (size // 2) + base_x // 2)
    if algorithm == WORKER:
        tiles[city] = 3 << 5
        tiles[city + 2] = faction
        struct.pack_into("<I", tiles, city + 8, 1)
    target = TILE_SIZE * (y * (size // 2) + x // 2)
    tiles[target] = altitude << 5 | data.get("rainfall", 0) << 3
    tiles[target + 2] = 0xff if algorithm == WORKER else faction
    tiles[target + 5] = data.get("rockiness", 0) << 6
    tiles[target + 7] = faction if algorithm == WORKER else 0
    struct.pack_into("<I", tiles, target + 8, bits | (0x80 if data.get("river", False) else 0))

    base = bytearray(BASE_STRIDE)
    struct.pack_into("<hh", base, 0, base_x, base_y)
    base[4], base[6] = faction, 1
    base[140] = (2 if data.get("headquarters") else 0) | (8 if data.get("recycling_tanks") else 0)
    base_address = BASE_TABLE + base_id * BASE_STRIDE
    f = FACTION_STRIDE * faction
    fixture = {
        MAP_POINTER: integers(TILE_BUFFER), HALF_WIDTH: integers(size // 2),
        0x9B8AF8: integers(size, size, 0), 0x9B8B14: integers(1),
        TILE_BUFFER: bytes(tiles), base_address: bytes(base), 0x918720: integers(base_address),
        0x95D3F4 + f: integers(0), 0x95D410 + f: integers(data.get("planet", 0)),
        0x95D4BC + f: integers(*data.get("fungus_potential", (0, 0, 0))),
        0x95A028: integers(-1), 0x95A0A0: integers(-1),  # no Merchant Exchange or governor
        0x95A298: integers(0), 0x95A2A4: integers(0), 0x9445FC: integers(0),
        REDUCTION: integers(0), ENERGY_CACHE: integers(0),
    }
    for i, row in enumerate(((1, 0, 0), (2, 1, 1), (2, 2, 2), (1, 2, 1), (1, 1, 1),
                             (1, 0, 0), (2, 1, 3), (2, 2, 2), (0, 6, 6))):
        fixture[0x9536B0 + i * 16] = integers(*row)
    if algorithm == land_worker.ALGORITHM:
        profile = land_worker.PROFILES[data["profile"]]
        fixture.update({
            0x9536E0: integers(*profile["forest"]), 0x953700: integers(profile["farm_nutrients"]),
            0x9BA44C: integers(profile["mine_without_road_limit"], profile["mine_nutrients"]),
            0x9BA474: integers(0, 0, 0), 0x9B7BCC: integers(-1, -1),
            0x95A0FC: bytes((1 << faction if data["cap_tech_owned"] else 0,)),
        })
    if algorithm == WORKER:
        # Distinct synthetic rows gate nutrient, mineral, energy and platform bonuses.
        fixture.update({0x9BA44C: integers(1, -1), 0x9BA474: integers(0, 1, 2),
                        0x9BA4CC: integers(3), 0x95A0FC: bytes([2 if data["lift_caps"] else 0] * 4)})
        for index in range(4):
            fixture[0x9B7BCC + 44 * index] = integers(-1, -1)
        for address in (0x690CA8, 0x690CCC):
            offset = address - IMAGE_BASE
            fixture[address] = image[offset:offset + 32]
    return (faction, base_id, x, y, 0), tuple(fixture.items())


def former_fixture(data, image):
    action = data["action"]
    chassis = 0 if data["altitude"] >= 3 else 3
    tile = bytearray(TILE_SIZE)
    tile[0] = data["altitude"] << 5
    tile[5] = data["rockiness"] << 6
    struct.pack_into("<I", tile, 8, sum(ITEMS[item] for item in data["items"]))
    vehicle = bytearray(52)
    struct.pack_into("<hh", vehicle, 0, 2, 2)
    struct.pack_into("<h", vehicle, 10, 1)
    vehicle[14], vehicle[17] = 1, action + 4
    vehicle[36], vehicle[37], vehicle[40] = 2, data["work_done"], data["moves_spent"]
    struct.pack_into("<hhh", vehicle, 46, -1, -1, -1)
    offset = SWITCH_TABLE - IMAGE_BASE
    flags = int(data["super_former"]) | (0x2000 if data["fungicidal"] else 0)
    fixture = {
        MAP_POINTER: integers(TILE_BUFFER), HALF_WIDTH: integers(4),
        TILE_BUFFER + TILE_SIZE * 9: bytes(tile), 0x9951B0: bytes(vehicle),
        0x959FD0: integers(1), 0x959FF0: integers(2), BASE_TABLE + 4: bytes((1,)),
        0x9B0208 + 52: integers(flags), 0x9B020C + 52: bytes((chassis, TERRAFORMING_UNIT, 0, 1)),
        0x9B0212 + 52: bytes((9,)), 0x9B7140 + 144 * chassis: bytes((1, int(chassis == 3))),
        0x9B6FB0 + 16 * TERRAFORMING_UNIT: bytes((0, 0, 9)), 0x9BA428: integers(3),
        0x95A024: integers(0 if data["weather_paradigm"] else -1),
        0x95A03C: integers(0 if data["xenoempathy_dome"] else -1),
        0x95A044: integers(-1), 0x95D430 + FACTION_STRIDE: integers(0),
        0x95A9A0 + 1436: integers(0), 0x95A9D0 + 1436: integers(0),
        0x6AFD08: integers(-1), 0x6AFDC8: integers(-1, -1),
        SWITCH_TABLE: image[offset:offset + 32],
    }
    for slot in {action, 1, 5, 6}:
        fixture[0x6AFD18 + 32 * slot] = integers(data["advanced_rule_turns"] if slot in (1, 6)
                                                   else data["rule_turns"])
    return tuple(fixture.items())


def probe(oracle, algorithm, data):
    if algorithm == FORMER:
        fixture = former_fixture(data, oracle.image)
        arguments = (0, data["action"])
        turns = oracle.execute(algorithm, (*arguments, 0), fixture, function=ESTIMATE,
                               dependencies=(HAS_ABILITY, HAS_TECH, *MOVEMENT), allow_argument_writes=True)
        points = oracle.execute(algorithm, arguments, fixture, function=CONTRIBUTION, dependencies=(HAS_ABILITY,))
        return {"remaining_turns": turns, "contribution_points": points}

    arguments, fixture = resource_fixture(algorithm, data, oracle.image)
    result, reductions = {}, {}
    for key, function in YIELDS.items():
        result[key], (reduction, cache) = oracle.execute(
            algorithm, arguments, fixture, function=function, dependencies=(BONUS[1:], FACILITY, HAS_TECH),
            mutable=SCRATCH, readback=SCRATCH, allow_argument_writes=True)
        reductions[key] = struct.unpack("<i", reduction)[0]
    if algorithm != WORKER:
        return result
    bonus = oracle.execute(algorithm, arguments[2:], fixture, function=BONUS)
    return {"yields": result, "reduction": reductions, "bonus_type": bonus,
            "base_energy_cache": struct.unpack("<i", cache)[0]}


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate))
