"""Observe the planet_busting terrain loop on an unoccupied synthetic map."""

import itertools
import struct

from combat_tactical import crt
from combat_tactical.checkpoints import Checkpoints, TILES, map_data, table, word
from original import _integer
from protocol import ProtocolError, _fields


ENTRY = 0x00500EDE
AFTER_LOWER = 0x00500F02
END = 0x00500F0E
FUNCTIONS = (
    ("planet_busting crater loop through its stop checkpoint", ENTRY, 0x00500F13),
    ("world_lower_alt", 0x005C23E0, 0x005C243B),
    ("world_alt_set", 0x005C2020, 0x005C2374),
    ("alt_set_both", 0x005918F0, 0x005919C0),
    ("alt_set", 0x00591290, 0x00591894),
    ("delete_landmark", 0x005927D0, 0x00592938),
    ("base_at", 0x004E3A50, 0x004E3B7F),
    ("veh_at", 0x005BFE90, 0x005BFF9E),
    ("stack_fix", 0x005B8E10, 0x005B8ED9),
    ("bonus_at", 0x00592030, 0x00592135),
    ("owner_set", 0x00591B10, 0x00591B48),
    *crt.FUNCTIONS,
)
WIDTH, HEIGHT = 12, 8
CENTERS = ((6, 4), (0, 0), (11, 7), (0, 4))
MAP_FLAGS = 0x0090D91C
ACTIVE = 0x0091561C


def validate(v):
    _fields(v, {"stage", "level", "surrounding", "steps", "center", "wrap", "seed"})
    if v["stage"] != "crater" or type(v["wrap"]) is not bool:
        raise ProtocolError("expected a crater stage and boolean wrap")
    for key, low, high in (("level", 0, 6), ("surrounding", 0, 6), ("steps", 0, 4),
                           ("seed", 0, 0xFFFFFFFF)):
        _integer(v[key], low, high, key)
    if (not isinstance(v["center"], list) or any(type(n) is not int for n in v["center"])
            or tuple(v["center"]) not in CENTERS):
        raise ProtocolError("unknown crater center")
    return v


def rows():
    for level, relative, steps in itertools.product(range(7), (-1, 0, 1), range(5)):
        surrounding = level + relative
        if 0 <= surrounding <= 6:
            yield dict(stage="crater", level=level, surrounding=surrounding, steps=steps,
                       center=[6, 4], wrap=False, seed=17)
    for center, wrap, levels, steps, seed in itertools.product(
            CENTERS[1:], (False, True), ((3, 4), (4, 3), (2, 1)),
            (1, 4), (0, 0xFFFFFFFF)):
        yield dict(stage="crater", level=levels[0], surrounding=levels[1], steps=steps,
                   center=list(center), wrap=wrap, seed=seed)


def tile(level):
    data = bytearray(44)
    data[:8] = bytes((level * 32 + 11, level * 24 + 6, 15, 1 if level >= 3 else 65,
                      255, 0x80 if level >= 3 else 0, 0, 255))
    # A road and a mine above sea level, an unimproved floor under water.
    items = 0x14 if level >= 3 else 0
    struct.pack_into("<9I", data, 8, items, 0, *([items] * 7))
    return data


def decode_tile(data):
    items, landmark, *visible = struct.unpack_from("<9I", data, 8)
    return dict(level=data[0] >> 5, weather=data[0] & 31, contour=data[1],
                occupancy_and_site=data[2], region=data[3], visibility=data[4], rocky=data[5] >> 6,
                worker_bits=data[5] & 63, flags=data[6], owner=struct.unpack_from("<b", data, 7)[0],
                items=items, landmark=landmark, faction_items=visible)


def probe(oracle, v):
    x, y = v["center"]
    center = (y * (WIDTH // 2) + x // 2) * 44
    tiles = tile(v["surrounding"]) * (WIDTH // 2 * HEIGHT)
    tiles[center:center + 44] = tile(v["level"])
    data = map_data(WIDTH, HEIGHT, tiles, wrap=v["wrap"])
    data.extend([
        (0x009A64D4, word(50)), (0x009A64C8, word(0)), (0x009A64CC, word(0)),
        (0x009B22EC, word(0)), (0x0094987C, word(0)), (0x00949878, word(19)),
        (0x009A649C, word(0)), (0x0068FB4C, struct.pack("<8i", *range(0, 192, 24))),
        # Eight inactive map windows for terrain invalidation.
        (0x007D3C3C, word(0x04000000) * 8), (0x0401DD74, word(0)),
        *crt.fixture(v["seed"]),
    ])
    for addr, length in ((0x0066EFBC, 289 * 4), (0x0066F440, 289 * 4), (0x0066F8C4, 36)):
        data.append(table(oracle.image, addr, length))
    mutable = [(TILES, TILES + len(tiles)), *crt.MUTABLE]
    for addr, size in ((MAP_FLAGS, 4), (ACTIVE, 4), (0x009B2290, 32), (0x009B22BC, 32)):
        data.append((addr, bytes(size)))
        mutable.append((addr, addr + size))
    cpu = Checkpoints(oracle, FUNCTIONS, data, mutable, locals_=((-8, v["steps"]),))
    crt.install(cpu)
    passes = []

    def after_pass():
        snapshot = decode_tile(cpu.read(TILES + center, 44))
        passes.append(dict(level=snapshot["level"], contour=snapshot["contour"],
                           seed=cpu.i32(crt.SEED) & 0xFFFFFFFF))

    cpu.watch[AFTER_LOWER] = after_pass
    cpu.until(ENTRY, (END,), {"esi": x, "edi": y})
    updated = cpu.read(TILES, len(tiles))
    changes = []
    for idx in range(WIDTH // 2 * HEIGHT):
        location = slice(idx * 44, (idx + 1) * 44)
        if tiles[location] == updated[location]:
            continue
        previous = decode_tile(tiles[location])
        current = decode_tile(updated[location])
        row, col = divmod(idx, WIDTH // 2)
        changes.append(dict(xy=[2 * col + (row & 1), row],
                            fields={k: value for k, value in current.items() if previous[k] != value}))
    return dict(passes=passes, changed_tiles=changes, seed=cpu.i32(crt.SEED) & 0xFFFFFFFF,
                map_flags=cpu.i32(MAP_FLAGS), planet_busting_active=cpu.i32(ACTIVE))
