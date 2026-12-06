"""Classic Planet Buster terrain loop on an unoccupied synthetic map."""

import struct

from classic_smac_combat import crt
from classic_smac_combat.checkpoints import Checkpoints, FRAME, SP, TILES, map_data, table, word
from combat_tactical.crater import WIDTH, HEIGHT, decode_tile, tile

ENTRY, AFTER_LOWER, END = 0x5158D0, 0x5158F8, 0x5158FE
MAP_FLAGS, ACTIVE = 0x917624, 0x91F308
BASE_AT = ("base_at", 0x4F9320, 0x4F944C)
VEH_AT = ("veh_at", 0x5D7FE0, 0x5D80EA)
STACK_FIX = ("stack_fix, local game", 0x5D04D0, 0x5D04ED)
FUNCTIONS = (
    ("planet_busting crater loop", ENTRY, END + 5),
    ("world_lower_alt", 0x5DA310, 0x5DA369),
    ("world_alt_set", 0x5D9F60, 0x5DA2AB),
    ("alt_set_both", 0x5A8D40, 0x5A8E0E),
    ("alt_set", 0x5A8690, 0x5A8CE2),
    ("delete_landmark", 0x5A9DC0, 0x5A9F29),
    ("bonus_at", 0x5A9460, 0x5A9564),
    ("owner_set", 0x5A8F60, 0x5A8F97),
    BASE_AT, VEH_AT, STACK_FIX, *crt.FUNCTIONS,
)


def probe(oracle, v):
    x, y = v["center"]
    center = (y * (WIDTH // 2) + x // 2) * 44
    tiles = tile(v["surrounding"]) * (WIDTH // 2 * HEIGHT)
    tiles[center:center + 44] = tile(v["level"])
    data = map_data(WIDTH, HEIGHT, tiles, wrap=v["wrap"])
    data.extend([
        (0x00959FDC, word(50)), (0x00959FD0, word(0)), (0x00959FD4, word(0)),
        (0x009BA7D0, word(0)), (0x009B8B04, word(0)), (0x009B8B00, word(19)),
        (0x00959FA4, word(0)), (0x006AEFA0, struct.pack("<8i", *range(0, 192, 24))),
        # Eight inactive map windows for terrain invalidation.
        (0x007F0B54, word(0x04000000) * 8), (0x0401DD74, word(0)),
        *crt.fixture(v["seed"]),
    ])
    for addr, length in ((0x00690D14, 289 * 4), (0x00691198, 289 * 4), (0x0069161C, 36)):
        data.append(table(oracle.image, addr, length))
    mutable = [(TILES, TILES + len(tiles)), *crt.MUTABLE]
    for addr, size in ((MAP_FLAGS, 4), (ACTIVE, 4), (0x009BA778, 32), (0x009BA798, 32)):
        data.append((addr, bytes(size)))
        mutable.append((addr, addr + size))
    cpu = Checkpoints(oracle, FUNCTIONS, data, mutable, locals_=((SP - FRAME + 0x10, v["steps"]), (SP - FRAME + 0x4C, y)))
    crt.install(cpu)
    passes = []

    def after_pass():
        snapshot = decode_tile(cpu.read(TILES + center, 44))
        passes.append(dict(level=snapshot["level"], contour=snapshot["contour"],
                           seed=cpu.i32(crt.SEED) & 0xFFFFFFFF))

    cpu.watch[AFTER_LOWER] = after_pass
    cpu.until(ENTRY, (END,), {"ebp": x})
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
