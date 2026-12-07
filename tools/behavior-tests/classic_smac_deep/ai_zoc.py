"""Measure four original zone-of-control queries on a small synthetic world."""

import struct

from classic_smac.core import FACTION_STRIDE
from classic_smac.runtime import IMAGE_BASE
from ai_mapgen.zoc_original import ALGORITHM, WIDTH, HEIGHT, RELATIONS, tile_offset

FUNCTIONS = (
    ("zoc_any", 0x5E0410, 0x5E04E0),
    ("zoc_veh", 0x5E04E0, 0x5E05C0),
    ("zoc_sea", 0x5E05C0, 0x5E0767),
    ("zoc_move", 0x5E0770, 0x5E07C4),
)
VEH_AT = ("veh_at", 0x5D7FE0, 0x5D80EA)
MAP = 0x700000
VEHICLES = 0x9951B0
DIRECTIONS = (0x690CA8, 0x690CCC)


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
        (0x9B9594, struct.pack("<I", MAP)),
        (0x9B8AF8, struct.pack("<ii", WIDTH, HEIGHT)),
        (0x6AEF44, struct.pack("<i", WIDTH // 2)),
        (0x9B8B14, struct.pack("<i", data["flat"])),
        (0x949308, struct.pack("<i", data["multiplayer"])),
        (0x959FD0, struct.pack("<i", len(vehicles) // 52)),
        (0x95D1C0 + observer * FACTION_STRIDE,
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
