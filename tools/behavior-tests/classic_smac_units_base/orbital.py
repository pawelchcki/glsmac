"""Record Classic orbital intake and specialist selection, accounting and mood."""

import argparse
import hashlib
from importlib.metadata import version
from pathlib import Path
import struct
import sys

from base_lifecycle import satellites_original as satellites, specialists_original as specialists
from base_lifecycle.runtime import BaseRuntime, FRAME
from classic_smac.economy_energy import BASE, BASE_SIZE, ENTRY
from classic_smac.tiles import FACTION_STRIDE, HALF_WIDTH, MAP_POINTER, TILE_SIZE
from classic_smac_deep.ecology_garrison import BASE_ID, CURRENT_BASE, HUMAN_MASK, ROWS
from protocol import ProtocolError, load_request, write_response
from unicorn_runtime import ProbeError, STACK_BASE

BEST = 0x4F98E0
CITIZENS = 0x96E2A8
CHOOSER = 0x40E858
SHOW, SKIP = 0x40E8C9, 0x40EAD6
AFTER_SPECIALISTS = 0x500E51
AGE = 0x50AC50
QUALIFIES, ORDINARY = 0x50AC7A, 0x50ACA8
YIELD, AFTER_ORBITALS = 0x4FD650, 0x4FD7BD


def validate(case):
    if case["algorithm"] == satellites.ALGORITHM:
        satellites.validate_case(case)
        if case["input"]["cloudbase_academy"] != "unbuilt":
            raise ProtocolError("Cloudbase Academy requires Alien Crossfire")
    elif case["algorithm"] == specialists.ALGORITHM:
        specialists.validate_input(case["input"])
    else:
        raise ProtocolError("unknown Classic orbital/specialist contract")


def initialize(rt, algorithm):
    orbital = algorithm == satellites.ALGORITHM
    width, height, count = (32, 16, 10) if orbital else (4, 4, 1)
    tile = bytearray(TILE_SIZE)
    tile[0], tile[2], tile[3], tile[4], tile[7] = 0x60, 15, 1, 0xFE, 0xFF
    rt.write(STACK_BASE, bytes(tile) * (width * height // 2))
    for address, value in ((MAP_POINTER, STACK_BASE), (0x9B8AF8, width), (0x9B8AFC, height),
                           (HALF_WIDTH, width // 2), (0x9B8B14, 1),
                           (0x959FD4, count), (0x959FD0, 0)):
        rt.write_int(address, value)
    for slot in range(count):
        rt.write(BASE + slot * BASE_SIZE, struct.pack("<hhBBB", slot * 2, 8 if orbital else 0, 1, 1, 1))
        square = STACK_BASE + ((8 if orbital else 0) * (width // 2) + slot) * TILE_SIZE
        rt.write(square + 2, b"\x01")
        rt.write(square + 7, b"\x01")
        rt.write_int(square + 8, 1)
    rt.write(0x95A01C, struct.pack("<33i", *([-1] * 33)))
    if not orbital:
        for i, row in enumerate(specialists.ROLES.values()):
            rt.write(CITIZENS + 28 * i + 8, struct.pack("<5i", *row))
        rt.write_int(HUMAN_MASK, 2)
        rt.write_int(0x9B8B10, 56)
        rt.write_int(0x95E200 + FACTION_STRIDE, 1)
        rt.write_int(0x918724, 0)


def set_base(rt, slot, owner, population):
    base = BASE + slot * BASE_SIZE
    rt.write(base + 4, bytes((owner, owner, population)))
    rt.write_int(CURRENT_BASE, base)
    rt.write_int(BASE_ID, slot)
    return base


def orbital_intake(rt, data):
    owner, slot = data["owner"], data["base_slot"]
    base = set_base(rt, slot, owner, data["population"])
    rival = owner % 7 + 1
    rt.write(HUMAN_MASK, bytes((1 << owner, 2 | (1 << owner) | (1 << rival))))
    if data["aerospace_complex"]:
        rt.write(base + 140 + 29 // 8, bytes([1 << (29 % 8)]))
    for index, tile_owner in ((slot, owner), (8, owner), (9, rival)):
        rt.write(BASE + index * BASE_SIZE + 4, bytes([tile_owner]))
        square = STACK_BASE + (128 + index) * TILE_SIZE
        rt.write(square + 2, bytes([tile_owner]))
        rt.write(square + 7, bytes([tile_owner]))
    rt.write_int(0x95A088, {"unbuilt": -1, "local": slot, "elsewhere": 8, "foreign": 9}[data["space_elevator"]])
    counts = [data["satellites"][name] for name in satellites.RESOURCES]
    rt.write(0x95D9AC + owner * FACTION_STRIDE, struct.pack("<4i", *counts))
    rt.write(0x95D9AC + rival * FACTION_STRIDE, struct.pack("<4i", 19, 23, 29, 31))
    rt.write(base + 188, struct.pack("<4i", -11, -12, -13, -14))
    rt.segment(YIELD, (AFTER_ORBITALS,))
    values = struct.unpack("<4i", rt.read(base + 188, 16))
    return dict(zip(("nutrient", "mineral", "energy", "fourth_intake_row"), values, strict=True))


def specialist_state(rt, data):
    base = set_base(rt, 0, 1, data["population"])
    rt.write(base + 140, b"\x02")  # Headquarters
    jobs = data["jobs"]
    packed = bytearray(8)
    for i, job in enumerate(jobs):
        packed[i // 2] |= specialists.NAMES.index(job) << (4 * (i % 2))
    rt.write(base + 132, bytes(packed))
    rt.write_int(base + 124, len(jobs) + data["overflow"])
    for tech in data["known_techs"]:
        rt.write(0x95A0FC + tech, b"\x02")
    rt.write_int(0x9BA454, data["minimum_size"])
    rt.write_int(0x95D1B0 + FACTION_STRIDE, data["difficulty"])
    rt.write_int(0x95D400 + FACTION_STRIDE, data["social_talent"])

    names = specialists.NAMES
    best = rt.cdecl(BEST)
    edited = data["edited_slot"]
    selected = 999  # Dialog sentinel for a new job
    if edited is not None:
        selected = names.index(jobs[edited]) if edited < 16 else best
    offered = []
    stack = FRAME - 256
    for i, name in enumerate(names):
        rt.write_int(stack + 0x18, i)
        rt.write_int(stack + 0x20, selected)
        if rt.segment(CHOOSER, (SHOW, SKIP), registers={"EBX": CITIZENS + 28*i + 12}) == SHOW:
            offered.append(name)

    income = {}

    def sample_income(_cpu, _pc, _size, _context):
        income.update((name, rt.read_int(base + 252 + 4*i))
                      for i, name in enumerate(("economy", "psych", "labs")))

    hook = rt._emu.hook_add(rt._uc.UC_HOOK_CODE, sample_income, begin=AFTER_SPECIALISTS, end=AFTER_SPECIALISTS)
    try:
        rt.cdecl(ENTRY, instruction_limit=200_000)
    finally:
        rt._emu.hook_del(hook)
    if not income:
        raise ProbeError("missed specialist income checkpoint")
    assigned = rt.read(base + 132, 8)
    return dict(best_job=names[best], offered_jobs=offered,
                assigned_jobs=[names[(assigned[i // 2] >> (4*(i % 2))) & 15] for i in range(len(jobs))],
                specialist_income=income,
                psych_rows=[{key: rt.read_int(address + 4*i) for key, address in ROWS.items()} for i in range(5)],
                final_mood={key: rt.read_int(base + 276 + 4*i) for i, key in enumerate(ROWS)},
                qualifies_for_golden_age=rt.segment(AGE, (QUALIFIES, ORDINARY)) == QUALIFIES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    try:
        args = parser.parse_args()
        cases = load_request()["cases"]
        for case in cases:
            validate(case)
        results = []
        for algorithm, observe in ((satellites.ALGORITHM, orbital_intake), (specialists.ALGORITHM, specialist_state)):
            rt = BaseRuntime(args.exe, edition="classic")
            initialize(rt, algorithm)
            rt.snapshot()
            for case in cases:
                if case["algorithm"] == algorithm:
                    rt.restore()
                    try:
                        output = observe(rt, case["input"])
                    except ProbeError as error:
                        raise ProbeError(f"{case['id']}: {error}") from error
                    results.append(dict(id=case["id"], status="ok", output=output))
        write_response(dict(kind="original-executable", name="smac-gog-classic",
                            executable_sha256=rt.executable_sha256, adapter_version=1,
                            adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                            engine="unicorn", engine_version=version("unicorn"), pefile_version=version("pefile"),
                            checkpoints=[hex(a) for a in (YIELD, AFTER_ORBITALS, BEST, CHOOSER, SHOW, SKIP,
                                                         ENTRY, AFTER_SPECIALISTS, AGE, QUALIFIES, ORDINARY)]), results)
    except (OSError, ProbeError, ProtocolError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
