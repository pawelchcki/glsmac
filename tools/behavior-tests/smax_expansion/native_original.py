"""Observe native lifecycle and predefined-prototype artillery eligibility in SMAX."""

import struct

from combat.trace_runner import run_adapter
from original import FACTION_STRIDE, IMAGE_BASE, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "smax_expansion.native.v1"
LIFECYCLE = ("morale_alien", 0x501350, 0x5014F1)
ARTILLERY = ("can_arty", 0x5C0DB0, 0x5C0E35)
ABILITY = ("has_abil", 0x5BF1F0, 0x5BF310)
FUNCTIONS = (LIFECYCLE, ARTILLERY, ABILITY)
VEHICLES = 0x952828
PROTOTYPES = 0x9AB868
TILES = 0x880000
WIDTH = HEIGHT = 8

# Tile masks index the 32 staggered tiles of an 8 x 8 world in row-major order.
MASK_MAX = (1 << 32) - 1
LIFE_FIELDS = {
    "turn": (0, 1000), "opponent": (0, 7), "major_atrocities": (0, 100),
    "tectonic_detonations": (0, 100), "vehicle_flags": (0, 0xFFFF),
    "vehicle_state": (0, MASK_MAX),
}
MAP_FIELDS = {
    "x": (0, WIDTH - 1), "y": (0, HEIGHT - 1), "fungus_tiles": (0, MASK_MAX),
    "upper_tiles": (0, MASK_MAX), "lower_altitude": (0, 7), "upper_altitude": (0, 7),
}
ARTILLERY_FIELDS = {
    "prototype": (0, 63), "triad": (0, 2), "weapon_rating": (-128, 127),
    "armor_rating": (-128, 127), "ability_bits": (0, MASK_MAX),
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported native unit contract")
    values = case["input"]
    _fields_by_query = {
        "lifecycle": LIFE_FIELDS | {"prototype": (0, 63)},
        "tower": LIFE_FIELDS | MAP_FIELDS,
        "artillery": ARTILLERY_FIELDS,
    }
    query = values.get("query") if isinstance(values, dict) else None
    if not isinstance(query, str) or query not in _fields_by_query:
        raise ProtocolError("expected lifecycle, tower or artillery query")
    bounds = _fields_by_query[query]
    fields = {"query", *bounds}
    if query == "tower":
        fields.add("flat")
    _fields(values, fields)
    for key, (low, high) in bounds.items():
        _integer(values[key], low, high, key)
    if query == "tower":
        if type(values["flat"]) is not bool or (values["x"] + values["y"]) % 2:
            raise ProtocolError("tower needs a valid staggered coordinate and boolean flat flag")
    if query == "lifecycle" and values["prototype"] == 19:
        raise ProtocolError("use a tower query for the Fungal Tower")
    return values


def tower_fixture(oracle, values):
    tiles = bytearray(WIDTH // 2 * HEIGHT * 44)
    for index in range(WIDTH // 2 * HEIGHT):
        altitude_key = "upper_altitude" if values["upper_tiles"] & (1 << index) else "lower_altitude"
        tiles[index * 44] = values[altitude_key] << 5
        if values["fungus_tiles"] & (1 << index):
            tiles[index * 44 + 8] = 0x20
    fixture = [
        (0x94988C, struct.pack("<I", values["flat"])),
        (0x949870, struct.pack("<ii", WIDTH, HEIGHT)),
        (0x68FAF0, struct.pack("<i", WIDTH // 2)),
        (0x94A30C, struct.pack("<I", TILES)),
        (TILES, bytes(tiles)),
    ]
    # The helper reads its own eight-neighbor offset tables from the pinned PE.
    for address in (0x66EFC0, 0x66F444):
        offset = address - IMAGE_BASE
        fixture.append((address, oracle.image[offset:offset + 8 * 4]))
    return fixture


def lifecycle(oracle, values):
    tower = values["query"] == "tower"
    prototype = 19 if tower else values["prototype"]
    opponent = values["opponent"]
    fixture = [
        (VEHICLES, struct.pack("<hhIHh", values.get("x", 4), values.get("y", 4),
                               values["vehicle_state"], values["vehicle_flags"], prototype)),
        (0x9A64D4, struct.pack("<i", values["turn"])),
        (0x96CBB8 + opponent * FACTION_STRIDE, struct.pack("<i", values["major_atrocities"])),
        (0x946138 + opponent * 4, struct.pack("<i", values["tectonic_detonations"])),
    ]
    if tower:
        fixture.extend(tower_fixture(oracle, values))
    grade = oracle.execute(ALGORITHM, (0, opponent), fixture, function=LIFECYCLE,
                           allow_argument_writes=True)
    return {"lifecycle": grade}


def observe(oracle, values):
    if values["query"] != "artillery":
        return lifecycle(oracle, values)
    proto = PROTOTYPES + 52 * values["prototype"]
    # Component IDs are deliberately distinct from the unit ID. The rules rows
    # supply the requested signed ratings, independent of installed text files.
    chassis, weapon, armor = 2, 3, 4
    fixture = (
        (proto + 32, struct.pack("<IBBB", values["ability_bits"], chassis, weapon, armor)),
        (0x94A379 + chassis * 144, bytes([values["triad"]])),
        (0x94AE68 + weapon * 16, struct.pack("<b", values["weapon_rating"])),
        (0x94F280 + armor * 16, struct.pack("<b", values["armor_rating"])),
    )
    return {
        label: oracle.execute(ALGORITHM, (values["prototype"], sea_mode), fixture,
                              function=ARTILLERY, dependencies=(ABILITY[1:],))
        for sea_mode, label in enumerate(("excluding_sea", "including_sea"))
    }


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
