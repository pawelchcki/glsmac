"""Observe nonlocal interceptor dispatch and its vehicle, tile and lift state."""

import struct

from combat.trace_runner import run_adapter
from original import IMAGE_BASE, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "combat.interceptor_dispatch.v1"
FUNCTIONS = (
    ("interceptor", 0x00506650, 0x00506A53),
    ("has_abil", 0x005BF1F0, 0x005BF310),
    ("abs", 0x00644F3A, 0x00644F45),
    ("range", 0x00422F00, 0x00422F1E),
    ("stack_check", 0x005B9580, 0x005B9BB8),
    ("veh_lift", 0x005BFFA0, 0x005C007F),
    ("veh_drop", 0x005C0080, 0x005C019C),
    ("veh_at", 0x005BFE90, 0x005BFF9E),
    ("owner_set", 0x00591B10, 0x00591B48),
    ("bit_set", 0x00591D60, 0x00591DA2),
)
WIDTH, HEIGHT = 16, 8
VEHICLES, PROTOTYPES, STRIDE = 0x00952828, 0x009AB868, 52
MAP = 0x009F0000
TILE_SIZE = 44
LIFT_X, LIFT_ID, LIFT_Y = 0x009B2278, 0x009B2280, 0x009B2284
SITE_BITS = {"base": 1, "airbase": 0x40000, "open_ocean": 0}
CARRIER_SWITCH_ENTRY = 0x005B9BD0
TRIADS = ("land", "sea", "air")
STATE_MASK = 0x03004304


def coordinate(value):
    if (not isinstance(value, list) or len(value) != 2 or any(type(n) is not int for n in value)
            or not 0 <= value[0] < WIDTH or not 0 <= value[1] < HEIGHT
            or (value[0] + value[1]) % 2):
        raise ProtocolError("expected an on-map staggered coordinate pair")
    return tuple(value)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported interception contract")
    values = case["input"]
    _fields(values, {"flat", "target", "units"})
    target = coordinate(values["target"])
    units = values["units"]
    if type(values["flat"]) is not bool or not isinstance(units, list) or len(units) > 2:
        raise ProtocolError("expected a flat-map flag and up to two vehicles")
    occupied = {}
    for unit in units:
        _fields(unit, {"position", "site", "owner", "triad", "air_superiority", "offense",
                       "reactor", "damage", "state", "order", "carrier_deck"})
        pos = coordinate(unit["position"])
        if unit["site"] not in ("base", "airbase", "open_ocean") or unit["triad"] not in TRIADS:
            raise ProtocolError("unsupported station or triad")
        _integer(unit["owner"], 1, 2, "owner")
        if type(unit["air_superiority"]) is not bool:
            raise ProtocolError("expected an Air Superiority flag")
        if type(unit["carrier_deck"]) is not bool or (unit["carrier_deck"] and unit["triad"] != "sea"):
            raise ProtocolError("only sea prototypes support Carrier Deck in this fixture")
        _integer(unit["offense"], 1, 16, "offense")
        _integer(unit["reactor"], 1, 4, "reactor")
        _integer(unit["damage"], 0, 10 * unit["reactor"] - 1, "damage")
        _integer(unit["order"], 0, 2, "order")
        _integer(unit["state"], 0, STATE_MASK, "state")
        if unit["state"] & ~STATE_MASK:
            raise ProtocolError("unsupported vehicle state bits")
        if pos == target and unit["owner"] != 1:
            raise ProtocolError("the dispatch destination cannot contain a rival")
        station = (unit["site"], unit["owner"])
        if occupied.setdefault(pos, station) != station:
            raise ProtocolError("stacked vehicles require the same station and faction")
    return values


def tile_offset(pos):
    x, y = pos
    return TILE_SIZE * (y * (WIDTH // 2) + x // 2)


def observe(oracle, values):
    units = values["units"]
    target = tuple(values["target"])
    points = sorted({target} | {tuple(unit["position"]) for unit in units})
    controls = [
        (0x009A64C8, struct.pack("<i", len(units))),
        (0x00939284, struct.pack("<i", 3)),  # observing faction
        (0x00949870, struct.pack("<ii", WIDTH, HEIGHT)),
        (0x0068FAF0, struct.pack("<i", WIDTH // 2)),
        (0x0094988C, bytes([int(values["flat"])])),
        (0x0094A30C, struct.pack("<I", MAP)),
    ]
    switch_offset = CARRIER_SWITCH_ENTRY - IMAGE_BASE
    controls.append((CARRIER_SWITCH_ENTRY, oracle.image[switch_offset:switch_offset + 4]))
    writable = []
    readback = []

    for triad in range(len(TRIADS)):
        controls.append((0x0094A379 + 144 * triad, bytes([triad])))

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
                         (0x0094AE68 + 16 * slot, bytes([unit["offense"]]))))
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
        ALGORITHM, (1, 2, *target), controls, function=FUNCTIONS[0],
        dependencies=[entry[1:] for entry in FUNCTIONS[1:]], mutable=writable, readback=readback,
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


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
