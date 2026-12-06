"""Observe the SMAX Former time estimate, contribution, and elevation fee."""

from pathlib import Path
import struct
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from original import FACTION_STRIDE, IMAGE_BASE, MAP_FLAGS, MAP_HALF_WIDTH, MAP_WIDTH
from protocol import ProtocolError, _fields
from world_rules.trace_runner import run


WORK = "world.former_work_estimate.v1"
FEE = "world.elevation_fee.v1"
ESTIMATE = ("action_terraform (estimate path)", 0x004C9B00, 0x004C9FA6)
CONTRIBUTION = ("contribution", 0x004C9A50, 0x004C9AFB)
PRICE = ("terraform_cost", 0x004C9420, 0x004C96D6)
FUNCTIONS = {WORK: [ESTIMATE, CONTRIBUTION], FEE: PRICE}

HAS_ABILITY = (0x005BF1F0, 0x005BF310)
WORK_DEPS = (HAS_ABILITY, (0x005B9F20, 0x005B9F89), (0x005C1540, 0x005C1752),
             (0x005C13B0, 0x005C1532), (0x005C0E40, 0x005C1143))
FEE_DEPS = ((0x004E3C60, 0x004E3D4B), (0x004E3D50, 0x004E3EEB), (0x00644F3A, 0x00644F45))
DISTANCE_SCRATCH = 0x0090EA04
TILE_ARRAY = 0x009F0000
BASE_TABLE = 0x0097D040
FACTION = 1
FOREIGN = 2
TARGET = (2, 2)
FORMER_DESIGN = 1
SWITCH_TABLE = 0x004CA76C
ITEM_BITS = {"road": 0x4, "fungus": 0x20, "river": 0x80, "farm": 0x8000, "forest": 0x200000}


def bounded(value, lo, hi, name):
    if type(value) is not int or not lo <= value <= hi:
        raise ProtocolError(f"{name} must be an integer in {lo}..{hi}")


def validate_case(case):
    data = case["input"]
    if case["algorithm"] == WORK:
        flags = ("super_former", "fungicidal", "weather_paradigm", "xenoempathy_dome")
        _fields(data, {"action", "altitude", "rockiness", "items", "rule_turns", "advanced_rule_turns",
                       "moves_spent", "work_done", *flags})
        bounded(data["action"], 0, 18, "action")
        bounded(data["rockiness"], 0, 2, "rockiness")
        bounded(data["moves_spent"], 0, 3, "moves_spent")
        bounded(data["work_done"], 0, 255, "work_done")
        for field in ("rule_turns", "advanced_rule_turns"):
            bounded(data[field], 1, 32, field)
        items = data["items"]
        if (type(items) is not list or any(type(item) is not str or item not in ITEM_BITS for item in items)
                or len(set(items)) != len(items)):
            raise ProtocolError("items must contain distinct supported tile flags")
    elif case["algorithm"] == FEE:
        flags = ("flat_map", "fungus", "doctrine_air_known", "discount", "pact")
        _fields(data, {"altitude", "bases", *flags})
        bases = data["bases"]
        if type(bases) is not list or len(bases) > 3:
            raise ProtocolError("bases must be a list of up to three bases")
        positions = set()
        for base in bases:
            _fields(base, {"owner", "x", "y", "population"})
            bounded(base["owner"], FACTION, FOREIGN, "base owner")
            bounded(base["x"], 0, 255, "base x")
            bounded(base["y"], 0, 255, "base y")
            bounded(base["population"], 1, 64, "base population")
            point = base["x"], base["y"]
            if point in positions or (point[0] + point[1]) % 2:
                raise ProtocolError("bases require distinct, valid staggered coordinates")
            positions.add(point)
    else:
        raise ProtocolError("unsupported terraforming contract")
    bounded(data["altitude"], 0, 7, "altitude")
    for field in flags:
        if type(data[field]) is not bool:
            raise ProtocolError(f"{field} must be boolean")


def word(value):
    return struct.pack("<i", value)


def map_fixture(width, altitude, rockiness, items):
    tile = bytearray(44)
    tile[0] = altitude << 5
    tile[5] = rockiness << 6
    struct.pack_into("<I", tile, 8, items)
    x, y = TARGET
    offset = 44 * (y * (width // 2) + x // 2)
    return [(MAP_HALF_WIDTH, word(width // 2)), (0x0094A30C, word(TILE_ARRAY)),
            (TILE_ARRAY + offset, bytes(tile))]


def work_fixture(data, image):
    action = data["action"]
    chassis = 0 if data["altitude"] >= 3 else 3
    triad = 0 if chassis == 0 else 1
    design = FORMER_DESIGN * 52
    ability_flags = int(data["super_former"]) | (0x2000 if data["fungicidal"] else 0)
    vehicle = bytearray(52)
    struct.pack_into("<hh", vehicle, 0, *TARGET)
    struct.pack_into("<h", vehicle, 10, FORMER_DESIGN)
    vehicle[14] = FACTION
    vehicle[17] = action + 4
    vehicle[36] = 2  # morale level
    vehicle[37] = data["work_done"]
    vehicle[40] = data["moves_spent"]
    struct.pack_into("<hhh", vehicle, 46, -1, -1, -1)  # home and both stack links

    tile_bits = sum(ITEM_BITS[item] for item in data["items"])
    fixture = map_fixture(8, data["altitude"], data["rockiness"], tile_bits)
    fixture.extend([
        (0x00952828, bytes(vehicle)), (0x009A64C8, word(1)), (0x009A64E8, word(1 << FACTION)),
        (0x009AB888 + design, word(ability_flags)),
        (0x009AB88C + design, bytes((chassis, 18, 0, 1))), (0x009AB892 + design, bytes((9,))),
        (0x0094A378 + chassis * 144, bytes((1, triad))),
        (0x0094AE68 + 18 * 16, bytes((0, 0, 9))), (0x00949738, word(3)),
        (0x009A653C, word(-1)),  # Maritime Control Center
        (0x0096CC68 + FACTION * FACTION_STRIDE, word(0)),  # social morale
        (0x00946F28 + FACTION * 1436, word(0)), (0x00946F58 + FACTION * 1436, word(0)),
        (0x009A651C, word(0 if data["weather_paradigm"] else -1)),
        (0x009A6534, word(0 if data["xenoempathy_dome"] else -1)),
        (BASE_TABLE + 4, bytes((FACTION,))),
        (0x00691880, word(-1)), (0x00691940, word(-1)), (0x00691944, word(-1)),
        (SWITCH_TABLE, image[SWITCH_TABLE - IMAGE_BASE:SWITCH_TABLE - IMAGE_BASE + 32]),
    ])
    for slot in sorted({action, 1, 5, 6}):
        rate = data["advanced_rule_turns"] if slot in (1, 6) else data["rule_turns"]
        fixture.append((0x00691890 + slot * 32, word(rate)))
    return fixture


def observe_fee(oracle, data):
    fixture = map_fixture(256, data["altitude"], 0, ITEM_BITS["fungus"] if data["fungus"] else 0)
    fixture.extend([
        (MAP_WIDTH, word(256)), (MAP_FLAGS, word(int(data["flat_map"]))),
        (0x009A6697, bytes((1 << FOREIGN if data["doctrine_air_known"] else 0,))),
        (0x00946F58 + FACTION * 1436, word(0x2000 if data["discount"] else 0)),
        (0x0096C9F8 + FACTION * FACTION_STRIDE + FOREIGN * 4, word(int(data["pact"]))),
        (0x009A64CC, word(len(data["bases"]))), (DISTANCE_SCRATCH, word(-1)),
    ])
    for index, base in enumerate(data["bases"]):
        record = struct.pack("<hhBBb", base["x"], base["y"], base["owner"], 0, base["population"])
        fixture.append((BASE_TABLE + 308 * index, record))
    scratch = ((DISTANCE_SCRATCH, DISTANCE_SCRATCH + 4),)
    credits, (distance,) = oracle.execute(
        FEE, (*TARGET, FACTION), fixture, function=PRICE, dependencies=FEE_DEPS,
        mutable=scratch, readback=scratch, allow_argument_writes=True,
    )
    return {"energy_credits": credits, "final_base_search_distance": struct.unpack("<i", distance)[0]}


def observe(oracle, case):
    data = case["input"]
    if case["algorithm"] == FEE:
        return observe_fee(oracle, data)
    fixture = work_fixture(data, oracle.image)
    turns = oracle.execute(WORK, (0, data["action"], 0), fixture, function=ESTIMATE,
                           dependencies=WORK_DEPS, allow_argument_writes=True)
    rate = oracle.execute(WORK, (0, data["action"]), fixture, function=CONTRIBUTION,
                          dependencies=(HAS_ABILITY,))
    return {"remaining_turns": turns, "contribution_points": rate}


if __name__ == "__main__":
    raise SystemExit(run(__file__, FUNCTIONS, validate_case, observe))
