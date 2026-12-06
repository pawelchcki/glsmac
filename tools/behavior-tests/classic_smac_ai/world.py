"""Classic strategy fixtures on the shared, fingerprint-gated Unicorn runtime."""

import argparse
import hashlib
from pathlib import Path
import platform
import sys

from ai_strategy import world as terrain
from ai_strategy.world import HEIGHT, TERRAIN, WIDTH, place, put, tile, tile_offset, words
from classic_smac.tiles import BASE_TABLE as BASE, FACTION_STRIDE, HALF_WIDTH, MAP_POINTER
import protocol
import unicorn_runtime
from unicorn_runtime import ProbeError, UnicornRuntime


TILES = 0x700000  # Synthetic board in unused writable PE storage.


def baseline(rt):
    put(rt, 0x9B8AF8, WIDTH, HEIGHT, 0)
    put(rt, HALF_WIDTH, WIDTH // 2)
    put(rt, MAP_POINTER, TILES)
    put(rt, 0x9B8B14, 1)  # Flat map
    put(rt, 0x959FD0, 0, 1)  # Vehicles, bases
    put(rt, 0x6AAE18, 0)
    put(rt, 0x918720, BASE, 0)  # Current base and owner cache
    rt.write(0x95A01C, b"\xff" * (4 * 33))  # Classic project owners
    put(rt, 0x95A0A0, -1)  # Planetary governor
    put(rt, 0x959FA4, 0x2000)  # No random pod scattering
    put(rt, 0x9BA42C, 2)
    put(rt, 0x9BA44C, 1, -1, 5)
    put(rt, 0x9BA474, -1, -1, -1)  # Lift resource caps
    for i, row in enumerate(((1, 0, 0), (2, 1, 1), (2, 2, 2), (1, 2, 1),
                             (1, 1, 1), (1, 0, 0), (2, 1, 3), (2, 2, 2), (0, 6, 6))):
        put(rt, 0x9536B0 + i * 16, *row, 0)
    rt.snapshot()


def run(module, entries, validate, observe, *, extra_sources=(), setup=baseline):
    parser = argparse.ArgumentParser(description="Record Classic SMAC strategic decisions")
    parser.add_argument("--exe", required=True, type=Path)
    exe = parser.parse_args().exe
    try:
        cases = protocol.load_request()["cases"]
        for case in cases:
            validate(case)
        rt = UnicornRuntime(exe, edition="classic")
        import pefile
        import unicorn

        setup(rt)
        rt.snapshot()
        rows = []
        for case in cases:
            rt.restore()
            try:
                output = observe(rt, case["algorithm"], case["input"])
            except ProbeError as error:
                raise ProbeError(f"{case['id']}: {error}") from error
            rows.append(dict(id=case["id"], status="ok", output=output))

        root = Path(__file__).resolve().parents[1]
        paths = (module, __file__, terrain.__file__, unicorn_runtime.__file__, protocol.__file__, *extra_sources)
        sources = {str(Path(p).resolve().relative_to(root)): hashlib.sha256(Path(p).read_bytes()).hexdigest()
                   for p in paths}
        protocol.write_response(dict(
            kind="original-executable", name="smac-gog-classic", executable_sha256=rt.executable_sha256,
            adapter_version=1, engine="unicorn", engine_version=unicorn.__version__,
            pefile_version=pefile.__version__, python_version=platform.python_version(),
            entries={key: hex(address) for key, address in entries.items()}, source_sha256=sources,
        ), rows)
    except (OSError, ProbeError, protocol.ProtocolError) as error:
        sys.exit(f"Classic strategy adapter: {error}")
