"""Observe Manifold Nexus control and its social effects for every playable slot."""

import struct

from combat.trace_runner import run_adapter
from economy.economy_social_original import CALCULATE, MODEL_BUFFER, RATINGS, RATING_BUFFER, TEMPLE
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields

ALGORITHM = "smax.manifold_nexus_roster.v1"
TERRITORY = ("whose_territory", 0x004E3EF0, 0x004E3F9D)
TILES = 0x009F1000
WIDTH, HEIGHT = 6, 3
SLOTS = range(1, 8)
LANDMARKS = {"none": 0, "nexus": 0x2000, "unity": 0x4000, "fossil": 0x8000,
             "nexus_and_fossil": 0xA000}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown Nexus contract")
    data = case["input"]
    _fields(data, {"tiles", "alien_mask", "innate_planet", "innate_research"})
    _integer(data["alien_mask"], 0, 254, "alien_mask")
    if data["alien_mask"] & 1:
        raise ProtocolError("alien_mask must select playable slots")
    for field in ("innate_planet", "innate_research"):
        if type(data[field]) is not list or len(data[field]) != 7:
            raise ProtocolError(f"{field} needs seven slot values")
        for value in data[field]:
            _integer(value, -4, 4, field)
    tiles = data["tiles"]
    if type(tiles) is not list or len(tiles) > WIDTH // 2 * HEIGHT:
        raise ProtocolError("expected at most nine map tiles")
    positions = set()
    for tile in tiles:
        _fields(tile, {"x", "y", "landmark", "code", "disabled", "owner", "visibility"})
        for key, low, high in (("x", 0, WIDTH - 1), ("y", 0, HEIGHT - 1),
                               ("code", 0, 127), ("owner", -1, 7), ("visibility", 0, 255)):
            _integer(tile[key], low, high, key)
        pos = tile["x"], tile["y"]
        if sum(pos) % 2 or pos in positions:
            raise ProtocolError("invalid or duplicate staggered tile")
        positions.add(pos)
        if type(tile["landmark"]) is not str or tile["landmark"] not in LANDMARKS:
            raise ProtocolError("unknown landmark")
        if type(tile["disabled"]) is not bool:
            raise ProtocolError("disabled must be boolean")
    return data


def fixture(data):
    tiles = bytearray(WIDTH // 2 * HEIGHT * 44)
    for tile in data["tiles"]:
        pos = (tile["y"] * (WIDTH // 2) + tile["x"] // 2) * 44
        tiles[pos + 4] = tile["visibility"]
        tiles[pos + 7] = tile["owner"] & 255
        word = LANDMARKS[tile["landmark"]] | tile["code"] << 24 | int(tile["disabled"]) << 31
        struct.pack_into("<I", tiles, pos + 12, word)
    fields = [
        (0x00949870, struct.pack("<ii", WIDTH, HEIGHT)), (0x0068FAF0, struct.pack("<i", WIDTH // 2)),
        (0x0094A30C, struct.pack("<I", TILES)), (TILES, bytes(tiles)),
        (0x009A64C0, bytes(4)),  # Normal game with empty treaty rows.
        (MODEL_BUFFER, bytes(16)), (RATING_BUFFER, bytes(44)), (0x0094B000, bytes(4 * 212)),
    ]
    for address in (0x009A6548, 0x009A6570, 0x009A6574, 0x009A6568):
        fields.append((address, struct.pack("<i", -1)))
    for slot in SLOTS:
        innate = [0] * len(RATINGS)
        innate[RATINGS.index("planet")] = data["innate_planet"][slot - 1]
        innate[RATINGS.index("research")] = data["innate_research"][slot - 1]
        fields.append((0x0096CCB0 + slot * FACTION_STRIDE, struct.pack("<11i", *innate)))
        fields.append((0x0096C9F8 + slot * FACTION_STRIDE, bytes(32)))
        flags = 0x80 if data["alien_mask"] & (1 << slot) else 0
        fields.append((0x00946F58 + slot * 1436, struct.pack("<ii", flags, 0)))
    return fields


def observe(oracle, data):
    controls = fixture(data)
    span = ((RATING_BUFFER, RATING_BUFFER + 44),)
    roster = []
    for slot in SLOTS:
        control = oracle.execute(ALGORITHM, (slot,), controls, function=TEMPLE,
                                 dependencies=(TERRITORY[1:],), timeout_microseconds=500000)
        if control not in (0, 1):
            raise ProbeError("has_temple returned a non-boolean value")
        _, (buffer,) = oracle.execute(
            ALGORITHM, (MODEL_BUFFER, RATING_BUFFER, slot, 0, 0), controls, function=CALCULATE,
            dependencies=(TEMPLE[1:], TERRITORY[1:]), mutable=span, readback=span,
            instruction_limit=6000, timeout_microseconds=500000)
        ratings = struct.unpack("<11i", buffer)
        roster.append({"faction": slot, "has_nexus": bool(control),
                       "planet": ratings[RATINGS.index("planet")],
                       "research": ratings[RATINGS.index("research")]})
    return {"factions": roster}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, (TEMPLE, TERRITORY, CALCULATE), validate_case, observe))
