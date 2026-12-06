"""Observe Classic air dispatch, vehicle stack links and tile changes."""
import struct

from classic_smac import combat as basic
from classic_smac.runtime import IMAGE_BASE
from combat.combat_interception_original import (ALGORITHM as INTERCEPT, WIDTH, HEIGHT,
                                                TRIADS, SITE_BITS, TILE_SIZE, tile_offset)

INTERCEPT_FUNCTIONS = (
    ("interceptor", 0x51A690, 0x51AA84),
    ("has_abil", 0x5D6310, 0x5D6330),
    ("range", 0x429660, 0x42967D),
    ("stack_check", 0x5D0C40, 0x5D1262),
    ("veh_lift", 0x5D80F0, 0x5D81CC),
    ("veh_drop", 0x5D81D0, 0x5D82E4),
    ("veh_at", 0x5D7FE0, 0x5D80EA),
    ("owner_set", 0x5A8F60, 0x5A8F97),
    ("bit_set", 0x5A91A0, 0x5A91E2),
)
MAP_FLAGS = 0x9B8B14
VEHICLES, PROTOTYPES, STRIDE = basic.VEHICLES, basic.PROTOTYPES, basic.RECORD_SIZE
MAP = 0x9F0000
LIFT_X, LIFT_ID, LIFT_Y = 0x9BA76C, 0x9BA764, 0x9BA768
CARRIER_SWITCH_ENTRY = 0x5D1264 + 6 * 4


def interception(oracle, values):
    units = values["units"]
    target = tuple(values["target"])
    points = sorted({target} | {tuple(unit["position"]) for unit in units})
    controls = [
        (0x959FD0, struct.pack("<i", len(units))),
        (0x9430D4, struct.pack("<i", 3)),  # observing faction
        (basic.MAP_DIMENSIONS, struct.pack("<ii", WIDTH, HEIGHT)),
        (basic.MAP_HALF_WIDTH, struct.pack("<i", WIDTH // 2)),
        (MAP_FLAGS, bytes([int(values["flat"])])),
        (basic.MAP_POINTER, struct.pack("<I", MAP)),
    ]
    switch_offset = CARRIER_SWITCH_ENTRY - IMAGE_BASE
    controls.append((CARRIER_SWITCH_ENTRY, oracle.image[switch_offset:switch_offset + 4]))
    writable = []
    readback = []

    for triad in range(len(TRIADS)):
        controls.append((basic.CHASSIS_TRIAD + 144 * triad, bytes([triad])))

    # Each coordinate has a synthetic record. Only named mutable tile fields may change.
    tiles = bytearray((bytes([96, 64, 15, 1, 255, 0, 0, 255]) + bytes(36)) * (WIDTH * HEIGHT // 2))
    for slot, unit in enumerate(units):
        proto_id = slot + 2
        pos = tuple(unit["position"])
        same_tile = [idx for idx, other in enumerate(units) if other["position"] == unit["position"]]
        index = same_tile.index(slot)
        previous = same_tile[index - 1] if index else -1
        following = same_tile[index + 1] if index + 1 < len(same_tile) else -1
        vehicle = bytearray(STRIDE)
        struct.pack_into("<hhI", vehicle, 0, *pos, unit["state"])
        struct.pack_into("<h", vehicle, 10, proto_id)
        vehicle[14] = unit["owner"]
        vehicle[16:18] = bytes([unit["damage"], unit["order"]])
        struct.pack_into("<hhh", vehicle, 46, -1, following, previous)
        prototype = bytearray(STRIDE)
        ability_mask = (0x20 if unit["air_superiority"] else 0) | (0x80 if unit["carrier_deck"] else 0)
        struct.pack_into("<I", prototype, 32, ability_mask)
        prototype[36:40] = bytes([TRIADS.index(unit["triad"]), slot, 0, unit["reactor"]])
        prototype[42] = 1  # conventional combat plan
        base = VEHICLES + STRIDE * slot
        controls.extend(((base, bytes(vehicle)), (PROTOTYPES + STRIDE * proto_id, bytes(prototype)),
                         (basic.WEAPON_OFFENSE + 16 * slot, bytes([unit["offense"]]))))
        writable.extend(((base, base + 8), (base + 17, base + 18), (base + 48, base + 52)))
        readback.append((base, base + STRIDE))
        off = tile_offset(pos)
        if unit["site"] == "open_ocean":
            tiles[off] = 32
        tiles[off + 2] = unit["owner"]
        items = SITE_BITS[unit["site"]] | 2
        if unit["triad"] != "air":
            items |= 0x100000
        existing, = struct.unpack_from("<I", tiles, off + 8)
        struct.pack_into("<I", tiles, off + 8, existing | items)
    controls.append((MAP, bytes(tiles)))
    for point in points:
        addr = MAP + tile_offset(point)
        writable.extend(((addr + 2, addr + 3), (addr + 8, addr + 12)))
        readback.append((addr, addr + TILE_SIZE))
    for addr in (LIFT_X, LIFT_Y, LIFT_ID):
        controls.append((addr, struct.pack("<i", -1)))
        writable.append((addr, addr + 4))
        readback.append((addr, addr + 4))

    result, output = oracle.execute(
        INTERCEPT, (1, 2, *target), controls, function=INTERCEPT_FUNCTIONS[0],
        dependencies=[entry[1:] for entry in INTERCEPT_FUNCTIONS[1:]], mutable=writable, readback=readback,
    )
    vehicles = []
    for row in output[:len(units)]:
        vehicles.append(dict(position=list(struct.unpack_from("<hh", row)), state=struct.unpack_from("<I", row, 4)[0],
                             damage=row[16], order=row[17], next=struct.unpack_from("<h", row, 48)[0],
                             previous=struct.unpack_from("<h", row, 50)[0]))
    locations = []
    for point, tile in zip(points, output[len(units):-3], strict=True):
        locations.append(dict(position=list(point), occupant=tile[2] & 15, items=struct.unpack_from("<I", tile, 8)[0]))
    x, y, lifted_id = (struct.unpack("<i", word)[0] for word in output[-3:])
    return dict(dispatched=result, units=vehicles, tiles=locations, lift=dict(position=[x, y], vehicle=lifted_id))
