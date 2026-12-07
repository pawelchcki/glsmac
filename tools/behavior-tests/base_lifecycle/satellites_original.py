"""Observe the orbital resource rows after initialization in original base_yield."""

import struct

from original import _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import STACK_BASE
from .runtime import BASE, BASE_STRIDE, FACTION_STRIDE, run, set_base, set_facilities


ALGORITHM = "base_lifecycle.orbital_output.v1"
FACTION_ORBITALS = 0x96D1E8
SPACE_ELEVATOR = 0x9A6580
CLOUDBASE_ACADEMY = 0x9A65A0
OUTPUT = 0xC0
RESOURCES = ("nutrient", "mineral", "energy", "defense")
HOSTS = ("unbuilt", "local", "elsewhere", "foreign")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown orbital contract")
    data = case["input"]
    _fields(data, {"owner", "base_slot", "population", "aerospace_complex", "space_elevator",
                   "cloudbase_academy", "satellites"})
    _integer(data["owner"], 1, 7, "owner")
    _integer(data["base_slot"], 0, 7, "base slot")
    _integer(data["population"], 1, 127, "population")
    if type(data["aerospace_complex"]) is not bool:
        raise ProtocolError("expected boolean for Aerospace Complex")
    for field in ("space_elevator", "cloudbase_academy"):
        if data[field] not in HOSTS:
            raise ProtocolError("unknown project host")
    _fields(data["satellites"], RESOURCES)
    for resource, count in data["satellites"].items():
        _integer(count, 0, 1024, resource)


def initialize(rt):
    # Ten occupied base squares on a flat 32 x 16 staggered map. This lets
    # farm_compute run normally before the orbital rows are initialized.
    tile = bytearray(44)
    tile[0], tile[2], tile[3], tile[4], tile[7] = 0x60, 15, 1, 0xFE, 0xFF
    rt.write(STACK_BASE, bytes(tile) * 256)
    for address, value in ((0x94A30C, STACK_BASE), (0x949870, 32), (0x949874, 16),
                           (0x68FAF0, 16), (0x94988C, 1), (0x9A6488, 1), (0x9A64CC, 10), (0x9A64C8, 0)):
        rt.write_int(address, value)
    for index in range(10):
        rt.write(BASE + index * BASE_STRIDE, struct.pack("<hhBBB", index * 2, 8, 1, 1, 1))
        tile_addr = STACK_BASE + (8 * 16 + index) * 44
        rt.write(tile_addr + 2, bytes([1]))
        rt.write(tile_addr + 7, bytes([1]))
        rt.write_int(tile_addr + 8, 1)


def observe(rt, data):
    owner, slot = data["owner"], data["base_slot"]
    base = set_base(rt, slot, owner, data["population"])
    rt.write(base, struct.pack("<hh", slot * 2, 8))
    rival = owner % 7 + 1
    rt.write(0x9A64E8, bytes((1 << owner, 2 | (1 << owner) | (1 << rival))))
    if data["aerospace_complex"]:
        set_facilities(rt, base, 29)
    # Two distinct project hosts beyond every possible current slot.
    rt.write(BASE + 8 * BASE_STRIDE + 4, bytes([owner]))
    rt.write(BASE + 9 * BASE_STRIDE + 4, bytes([rival]))
    for index, tile_owner in ((slot, owner), (8, owner), (9, rival)):
        tile_addr = STACK_BASE + (8 * 16 + index) * 44
        rt.write(tile_addr + 2, bytes([tile_owner]))
        rt.write(tile_addr + 7, bytes([tile_owner]))
    host_ids = dict(unbuilt=-1, local=slot, elsewhere=8, foreign=9)
    for address, field in ((SPACE_ELEVATOR, "space_elevator"), (CLOUDBASE_ACADEMY, "cloudbase_academy")):
        rt.write_int(address, host_ids[data[field]])
    counts = [data["satellites"][key] for key in RESOURCES]
    rt.write(FACTION_ORBITALS + owner * FACTION_STRIDE, struct.pack("<4i", *counts))
    rt.write(FACTION_ORBITALS + rival * FACTION_STRIDE, struct.pack("<4i", 19, 23, 29, 31))
    rt.write(base + OUTPUT, struct.pack("<4i", -11, -12, -13, -14))
    rt.segment(0x4E80B0, (0x4E824B,))
    nutrient, mineral, energy, unused = struct.unpack("<4i", rt.read(base + OUTPUT, 16))
    return dict(nutrient=nutrient, mineral=mineral, energy=energy, fourth_intake_row=unused)


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize))
