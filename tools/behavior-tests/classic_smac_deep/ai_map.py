"""Observe climate edits, surface elevation, and seeded bonus and pod classifiers."""

import struct

from classic_smac.runtime import IMAGE_BASE, run
from ai_mapgen.map_original import BONUS, EDIT, ELEVATION, WIDTH, HEIGHT, read_edit_state, validate_case, word

ENTRIES = {
    "alt_at": (0x514EA0, 0x514EC9),
    "alt_detail_at": (0x514ED0, 0x514EF7),
    "is_ocean": (0x514F00, 0x514F2F),
    "region_at": (0x514F30, 0x514F57),
    "elev_at": (0x5A8E10, 0x5A8EC3),
    "climate_set": (0x5A8ED0, 0x5A8F1D),
    "rocky_set": (0x5A9010, 0x5A905D),
    "region_set": (0x5A8FE0, 0x5A9007),
    "bonus_at": (0x5A9460, 0x5A9564),
    "goody_at": (0x5A9570, 0x5A9671),
}
TILE_ARRAY = 0x00700000
TILE_STRIDE = 44
DRAW_STATE = 0x917624
CONTOUR_LEVELS = 0x6AEF74
POD_COEFFICIENTS = 0x6AEFCC


def image_field(oracle, address, length):
    offset = address - IMAGE_BASE
    return address, oracle.image[offset:offset + length]


def execute(oracle, name, args, fields, **options):
    return oracle.execute(name, args, fields, function=(name, *ENTRIES[name]),
                          timeout_microseconds=250_000, **options)


def record_case(oracle, algorithm, data):
    xy = (data["x"], data["y"])
    address = TILE_ARRAY + (xy[1] * (WIDTH // 2) + xy[0] // 2) * TILE_STRIDE
    common = [(0x6AEF44, word(WIDTH // 2)), (0x9B9594, word(TILE_ARRAY))]
    tile = bytearray(TILE_STRIDE)
    if algorithm == ELEVATION:
        tile[:2] = bytes((data["climate"], data["contour"]))
        fields = common + [(address, bytes(tile)), (0x9B8B04, word(data["sea_level"])),
                           image_field(oracle, CONTOUR_LEVELS, 8 * 4)]
        return {
            "altitude": execute(oracle, "alt_at", xy, fields),
            "contour": execute(oracle, "alt_detail_at", xy, fields),
            "ocean": execute(oracle, "is_ocean", xy, fields),
            "elevation_m": execute(oracle, "elev_at", xy, fields, allow_argument_writes=True),
        }
    if algorithm == BONUS:
        tile[0] = data["altitude"] << 5
        struct.pack_into("<I", tile, 8, data["items"])
        fields = common + [(address, bytes(tile)), (0x9B8B00, word(data["map_seed"])),
                           (0x959FA4, word(0x2000 if data["no_scattering"] else 0)),
                           image_field(oracle, POD_COEFFICIENTS, 8)]
        return {"bonus_type": execute(oracle, "bonus_at", xy, fields, allow_argument_writes=True),
                "pod_code": execute(oracle, "goody_at", xy, fields)}

    tile[0], tile[3], tile[5] = data["climate"], data["region"], data["rocky_flags"]
    struct.pack_into("<I", tile, 12, data["landmarks"])
    draw = word(data["draw_state"])
    tile_range = (address, address + TILE_STRIDE)
    draw_range = (DRAW_STATE, DRAW_STATE + 4)
    output = {}
    for name, argument, offset in (("climate_set", "rain_to", 0), ("rocky_set", "rock_to", 5),
                                   ("region_set", "region_to", 3)):
        writable = [(address + offset, address + offset + 1)]
        if name != "region_set":
            writable.extend([(address + 12, address + 16), draw_range])
        fields = common + [(address, bytes(tile)), (DRAW_STATE, draw)]
        _, (tile, draw) = execute(oracle, name, (*xy, data[argument]), fields,
                                  mutable=writable, readback=[tile_range, draw_range])
        output[name] = read_edit_state(tile, draw)
    output["region_at"] = execute(oracle, "region_at", xy, common + [(address, tile)])
    return output


MAP_CALLS = {
    ELEVATION: ("alt_at", "alt_detail_at", "is_ocean", "elev_at"),
    EDIT: ("climate_set", "rocky_set", "region_set", "region_at"),
    BONUS: ("bonus_at", "goody_at"),
}
FUNCTIONS = {algorithm: [(name, *ENTRIES[name]) for name in names]
             for algorithm, names in MAP_CALLS.items()}


def validate(algorithm, data):
    validate_case({"algorithm": algorithm, "input": data})


if __name__ == "__main__":
    raise SystemExit(run(record_case, FUNCTIONS, validate))
