"""Measure four original zone-of-control queries on a small synthetic world."""

import struct

from original import FACTION_STRIDE, IMAGE_BASE
from protocol import ProtocolError
from ai_mapgen.runner import boolean, fields, integer, run


ALGORITHM = "map.zone_of_control.v1"
FUNCTIONS = (
    ("zoc_any", 0x5C89F0, 0x5C8AC0),
    ("zoc_veh", 0x5C8AC0, 0x5C8B97),
    ("zoc_sea", 0x5C8BA0, 0x5C8D36),
    ("zoc_move", 0x5C8D40, 0x5C8D96),
)
VEH_AT = ("veh_at", 0x5BFE90, 0x5BFF9E)
WIDTH, HEIGHT = 12, 8
MAP = 0x700000
VEHICLES = 0x952828
DIRECTIONS = (0x66EF50, 0x66EF74)
RELATIONS = {"none": 0, "pact": 1, "treaty": 2, "vendetta": 16}


def check_position(pos):
    if not isinstance(pos, list) or len(pos) != 2:
        raise ProtocolError("expected [x, y]")
    x, y = pos
    integer(x, 0, WIDTH - 1, "x")
    integer(y, 0, HEIGHT - 1, "y")
    if (x + y) % 2:
        raise ProtocolError("coordinate has wrong parity")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported zone-of-control algorithm")
    data = case["input"]
    fields(data, ("observer", "flat", "multiplayer", "at", "altitude", "base_owner",
                  "occupants", "relations"))
    integer(data["observer"], 1, 7, "observer")
    boolean(data["flat"], "flat")
    boolean(data["multiplayer"], "multiplayer")
    check_position(data["at"])
    integer(data["altitude"], 0, 7, "altitude")
    if data["base_owner"] is not None:
        integer(data["base_owner"], 0, 7, "base_owner")
    relations = data["relations"]
    if (not isinstance(relations, list) or len(relations) != 8
            or any(not isinstance(r, str) or r not in RELATIONS for r in relations)):
        raise ProtocolError("expected eight directed relations")
    occupants = data["occupants"]
    if not isinstance(occupants, list) or len(occupants) > 8:
        raise ProtocolError("expected up to eight occupied tiles")
    positions = {tuple(data["at"])}
    for tile in occupants:
        fields(tile, ("at", "altitude", "owner", "base", "stack"))
        check_position(tile["at"])
        pos = tuple(tile["at"])
        if pos in positions:
            raise ProtocolError("duplicate occupied tile or occupied query coordinate")
        positions.add(pos)
        integer(tile["altitude"], 0, 7, "tile altitude")
        integer(tile["owner"], 0, 7, "occupant owner")
        boolean(tile["base"], "base marker")
        stack = tile["stack"]
        if not isinstance(stack, list) or len(stack) > 3 or (not stack and not tile["base"]):
            raise ProtocolError("invalid stack on occupied tile")
        for unit in stack:
            fields(unit, ("invisible", "visible_to"))
            boolean(unit["invisible"], "invisible")
            integer(unit["visible_to"], 0, 255, "visible_to")


def tile_offset(at):
    x, y = at
    return (y * (WIDTH // 2) + x // 2) * 44


def record_case(oracle, _algorithm, data):
    tiles = bytearray(WIDTH // 2 * HEIGHT * 44)
    vehicles = bytearray()
    query = tile_offset(data["at"])
    tiles[query] = data["altitude"] << 5
    if data["base_owner"] is not None:
        tiles[query + 8] = 1
        tiles[query + 2] = data["base_owner"]
    for tile in data["occupants"]:
        offset = tile_offset(tile["at"])
        stack = tile["stack"]
        tiles[offset] = tile["altitude"] << 5
        tiles[offset + 2] = tile["owner"]
        tiles[offset + 8] = int(tile["base"]) | (2 if stack else 0)
        for i, unit in enumerate(stack):
            slot = len(vehicles) // 52
            row = bytearray(52)
            struct.pack_into("<hh", row, 0, *tile["at"])
            struct.pack_into("<H", row, 8, 0x400 if unit["invisible"] else 0)
            row[14] = tile["owner"]
            row[39] = unit["visible_to"]
            struct.pack_into("<hh", row, 48, slot + 1 if i + 1 < len(stack) else -1,
                             slot - 1 if i else -1)
            vehicles.extend(row)
    observer = data["observer"]
    fixtures = [
        (MAP, bytes(tiles)),
        (0x94A30C, struct.pack("<I", MAP)),
        (0x949870, struct.pack("<ii", WIDTH, HEIGHT)),
        (0x68FAF0, struct.pack("<i", WIDTH // 2)),
        (0x94988C, struct.pack("<i", data["flat"])),
        (0x93F660, struct.pack("<i", data["multiplayer"])),
        (0x9A64C8, struct.pack("<i", len(vehicles) // 52)),
        (0x96C9F8 + observer * FACTION_STRIDE,
         struct.pack("<8I", *(RELATIONS[r] for r in data["relations"]))),
    ]
    if vehicles:
        fixtures.append((VEHICLES, bytes(vehicles)))
    # Resolve each direction using the verified image's own eight-element tables.
    for address in DIRECTIONS:
        offset = address - IMAGE_BASE
        fixtures.append((address, oracle.image[offset:offset + 8 * 4]))
    args = (*data["at"], observer)
    outputs = {}
    for function in FUNCTIONS:
        deps = ()
        if function == FUNCTIONS[2]:
            deps = (VEH_AT[1:],)
        if function == FUNCTIONS[3]:
            deps = (FUNCTIONS[2][1:], VEH_AT[1:])
        outputs[function[0]] = oracle.execute(ALGORITHM, args, fixtures, function=function,
                                              dependencies=deps, instruction_limit=6000)
    return outputs


if __name__ == "__main__":
    run(__file__, (*FUNCTIONS, VEH_AT), validate_case, record_case)
