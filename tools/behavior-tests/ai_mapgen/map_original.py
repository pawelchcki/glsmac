"""Observe climate edits, surface elevation, and seeded bonus and pod classifiers."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

from original import EXECUTABLE_SHA256, IMAGE_BASE, OriginalOracle, ProbeError, load_image
from protocol import ProtocolError, _fields, load_request, write_response


ELEVATION = "map.tile_elevation.v1"
EDIT = "map.tile_climate_edit.v1"
BONUS = "map.seeded_bonus_pod.v1"
ENTRIES = {
    "alt_at": (0x00500150, 0x0050017B),
    "alt_detail_at": (0x00500180, 0x005001A9),
    "is_ocean": (0x005001E0, 0x00500211),
    "region_at": (0x00500220, 0x00500249),
    "elev_at": (0x005919C0, 0x00591A77),
    "climate_set": (0x00591A80, 0x00591ACE),
    "rocky_set": (0x00591BC0, 0x00591C0E),
    "region_set": (0x00591B90, 0x00591BB8),
    "bonus_at": (0x00592030, 0x00592135),
    "goody_at": (0x00592140, 0x00592248),
}
TILE_ARRAY = 0x00700000
TILE_STRIDE = 44
WIDTH = 64
HEIGHT = 32
DRAW_STATE = 0x0090D91C
CONTOUR_LEVELS = 0x0068FB20
POD_COEFFICIENTS = 0x0068FB78


def validate_case(case):
    algorithm, data = case["algorithm"], case["input"]
    limits = {"x": (0, WIDTH - 1), "y": (0, HEIGHT - 1)}
    if algorithm == ELEVATION:
        limits.update(climate=(0, 255), contour=(0, 255), sea_level=(-64, 64))
    elif algorithm == EDIT:
        limits.update(climate=(0, 255), rocky_flags=(0, 255), region=(0, 255),
                      landmarks=(0, 0xFFFFFFFF), draw_state=(0, 0xFFFFFFFF),
                      rain_to=(0, 3), rock_to=(0, 3), region_to=(0, 255))
    elif algorithm == BONUS:
        limits.update(altitude=(0, 7), items=(0, 0xFFFFFFFF), map_seed=(0, 65535))
    else:
        raise ProtocolError(f"unknown map contract {algorithm}")
    _fields(data, set(limits) | ({"no_scattering"} if algorithm == BONUS else set()))
    for key, (low, high) in limits.items():
        if type(data[key]) is not int or not low <= data[key] <= high:
            raise ProtocolError(f"{key} must be an integer in {low}..{high}")
    if (data["x"] + data["y"]) % 2:
        raise ProtocolError("expected a tile on the staggered grid")
    if algorithm == BONUS and type(data["no_scattering"]) is not bool:
        raise ProtocolError("no_scattering must be boolean")
    return data


def word(value):
    return struct.pack("<I", value & 0xFFFFFFFF)


def image_field(oracle, address, length):
    offset = address - IMAGE_BASE
    return address, oracle.image[offset:offset + length]


def execute(oracle, name, args, fields, **options):
    return oracle.execute(name, args, fields, function=(name, *ENTRIES[name]),
                          timeout_microseconds=250_000, **options)


def read_edit_state(tile, draw_state):
    return dict(climate=tile[0], rocky_flags=tile[5], region=tile[3],
                landmarks=struct.unpack_from("<I", tile, 12)[0],
                draw_state=int.from_bytes(draw_state, "little"))


def record_case(oracle, algorithm, data):
    xy = (data["x"], data["y"])
    address = TILE_ARRAY + (xy[1] * (WIDTH // 2) + xy[0] // 2) * TILE_STRIDE
    common = [(0x0068FAF0, word(WIDTH // 2)), (0x0094A30C, word(TILE_ARRAY))]
    tile = bytearray(TILE_STRIDE)
    if algorithm == ELEVATION:
        tile[:2] = bytes((data["climate"], data["contour"]))
        fields = common + [(address, bytes(tile)), (0x0094987C, word(data["sea_level"])),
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
        fields = common + [(address, bytes(tile)), (0x00949878, word(data["map_seed"])),
                           (0x009A649C, word(0x2000 if data["no_scattering"] else 0)),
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        validate_case(case)
    oracle = OriginalOracle(load_image(args.exe))
    import pefile
    metadata = dict(
        name="smacx-original-map", kind="original-executable", adapter_version=1,
        executable_sha256=EXECUTABLE_SHA256, engine="unicorn",
        engine_version=oracle.unicorn.__version__, pefile_version=pefile.__version__,
        adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        oracle_sha256=hashlib.sha256((Path(__file__).parents[1] / "original.py").read_bytes()).hexdigest(),
        functions=[dict(name=name, entry=f"0x{start:08X}", end=f"0x{end:08X}")
                   for name, (start, end) in ENTRIES.items()],
    )
    write_response(metadata, [
        dict(id=case["id"], status="ok", output=record_case(oracle, case["algorithm"], case["input"]))
        for case in cases
    ])


if __name__ == "__main__":
    try:
        main()
    except (ProtocolError, ProbeError, OSError) as exc:
        sys.exit(f"original map adapter: {exc}")
