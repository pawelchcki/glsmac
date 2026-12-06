"""Synthetic staggered maps and reproducible, isolated original game calls."""

import argparse
import hashlib
from pathlib import Path
import platform
import struct
import sys

import protocol
import unicorn_runtime
from unicorn_runtime import ProbeError, UnicornRuntime

WIDTH, HEIGHT = 24, 16
TILES, BASE = 0x00700000, 0x0097D040
FACTION_STRIDE = 0x20CC
# Altitude class, rainfall, rockiness, improvement flags.
TERRAIN = {
    "arid": (3, 0, 0, 0), "moist": (3, 1, 0, 0), "rainy": (3, 2, 0, 0),
    "farm": (3, 2, 0, 0x8000), "river": (3, 1, 0, 0x80),
    "mine": (4, 0, 2, 0x14), "rocky": (4, 0, 2, 0),
    "rolling": (4, 1, 1, 0), "solar": (5, 1, 1, 0x40),
    "forest": (3, 0, 0, 0x200000), "fungus": (3, 0, 0, 0x20),
    "monolith": (3, 0, 0, 0x2000), "borehole": (3, 0, 0, 0x1000000),
    "ocean": (1, 0, 0, 0), "shelf": (2, 0, 0, 0), "kelp": (2, 0, 0, 0x8000),
    "sea_fungus": (2, 0, 0, 0x20), "platform": (2, 0, 0, 0x8010),
    "tidal": (2, 0, 0, 0x8040),
}


def put(runtime, address, *values):
    runtime.write(address, struct.pack(f"<{len(values)}I", *(v & 0xFFFFFFFF for v in values)))


def words(runtime, address, count):
    return struct.unpack(f"<{count}i", runtime.read(address, 4 * count))


def tile_offset(x, y):
    return 44 * (y * (WIDTH // 2) + x // 2)


def tile(kind, *, occupant=15, owner=-1, extra=0):
    altitude, rain, rocky, items = TERRAIN[kind]
    value = bytearray(44)
    struct.pack_into("<8BI", value, 0, altitude * 32 + rain * 8, altitude * 20,
                     occupant, 1 if altitude >= 3 else 65, 255, rocky * 64, 0,
                     owner & 255, items | extra)
    struct.pack_into("<7I", value, 16, *([items | extra] * 7))
    return value


def place(tiles, x, y, kind, **kwargs):
    offset = tile_offset(x, y)
    tiles[offset:offset + 44] = tile(kind, **kwargs)


def baseline(runtime):
    put(runtime, 0x949870, WIDTH, HEIGHT, 0)
    put(runtime, 0x68FAF0, WIDTH // 2)
    put(runtime, 0x94A30C, TILES)
    put(runtime, 0x94988C, 1)  # flat map
    put(runtime, 0x9A64C8, 0, 1)  # no vehicles, one base
    put(runtime, 0x689370, 0)
    put(runtime, 0x90EA30, BASE, 0)
    put(runtime, 0x9A6614, -1)  # no planetary governor
    runtime.write(0x9A6514, b'\xff' * (4 * 64))  # unbuilt projects
    put(runtime, 0x9A649C, 0x2000)  # no random pod scattering
    put(runtime, 0x94973C, 2)  # food per citizen
    put(runtime, 0x94975C, 1, -1, 5)  # mines and specialist population threshold
    put(runtime, 0x949784, -1, -1, -1)  # lifted resource caps
    for i, row in enumerate(((1, 0, 0), (2, 1, 1), (2, 2, 2), (1, 2, 1),
                             (1, 1, 1), (1, 0, 0), (2, 1, 3), (2, 2, 2), (0, 6, 6))):
        put(runtime, 0x945F50 + i * 16, *row, 0)
    runtime.snapshot()


def run(module, entries, validate, observe, *, extra_sources=()):
    parser = argparse.ArgumentParser(description="Run bounded original strategy decisions")
    parser.add_argument("--exe", required=True, type=Path)
    try:
        cases = protocol.load_request()["cases"]
        for case in cases:
            validate(case)
        runtime = UnicornRuntime(parser.parse_args().exe, edition="alien-crossfire")
        import pefile
        import unicorn
        baseline(runtime)
        paths = map(Path, (module, __file__, unicorn_runtime.__file__, protocol.__file__, *extra_sources))
        metadata = dict(kind="original-executable", name="smacx-original",
                        executable_sha256=runtime.executable_sha256, adapter_version=1,
                        engine="unicorn", engine_version=unicorn.__version__,
                        pefile_version=pefile.__version__, python_version=platform.python_version(),
                        entries={k: hex(v) for k, v in entries.items()},
                        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
        rows = []
        for case in cases:
            runtime.restore()
            try:
                output = observe(runtime, case["algorithm"], case["input"])
            except ProbeError as exc:
                raise ProbeError(f"{case['id']}: {exc}") from exc
            rows.append(dict(id=case["id"], status="ok", output=output))
        protocol.write_response(metadata, rows)
    except (OSError, ProbeError, protocol.ProtocolError) as exc:
        sys.exit(f"original adapter: {exc}")
