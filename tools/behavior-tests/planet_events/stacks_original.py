"""Measure linked vehicle stacks, tile transfers and sensor sources in SMAX."""

import argparse
from pathlib import Path
import struct
import sys

from combat.trace_runner import source_hash
from original import _integer
from planet_events import designs, placements
from protocol import ProtocolError, _fields, load_request, write_response
import unicorn_runtime
from unicorn_runtime import ProbeError, UnicornRuntime

ALGORITHM = "planet_events.stack_and_sensor.v1"
VEH_AT, STACK_CHECK = 0x5BFE90, 0x5B9580
LIFT, DROP, SENSOR = 0x5BFFA0, 0x5C0080, 0x5BF010
TILES, BASES, VEHICLES, PROTOTYPES = 0x700000, 0x97D040, 0x952828, 0x9AB868
WIDTH, HEIGHT, TILE_SIZE = 16, 8, 44
SITES = ((0, 0), (15, 7))
# Synthetic predefined designs. Each row has an independent component record.
# Order: triad, offense, armor, abilities, cost, plan, carry capacity, missile.
DESIGNS = ((0, 1, 1, 0, 1, 0, 0, 0), (1, -1, -1, 0x8000, 8, 2, 4, 0),
           (2, 12, 3, 0x10000, 127, 1, 0, 0), (0, 0, 4, 0x18000, 16, 6, 0, 0),
           (1, 4, 2, 0x1000, 21, 7, 6, 0), (2, 99, 1, 0x8000, 64, 3, 0, 1))


def coord(x, y):
    _integer(x, 0, WIDTH - 1, "x")
    _integer(y, 0, HEIGHT - 1, "y")
    if (x + y) % 2:
        raise ProtocolError("expected a staggered-grid tile")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported stack contract")
    d = case["input"]
    if d.get("operation") == "design":
        return designs.validate(d)
    if d.get("operation") == "placement":
        return placements.validate(d)
    if d.get("operation") == "sensor":
        _fields(d, {"operation", "x", "y", "items", "flat", "bases"})
        coord(d["x"], d["y"])
        if type(d["flat"]) is not bool:
            raise ProtocolError("flat must be boolean")
        _integer(d["items"], 0, 0xFFFFFFFF, "tile improvement mask")
        if not isinstance(d["bases"], list) or len(d["bases"]) > 8:
            raise ProtocolError("expected up to eight bases")
        positions = set()
        for row in d["bases"]:
            _fields(row, {"x", "y", "survey"})
            coord(row["x"], row["y"])
            pos = (row["x"], row["y"])
            if pos in positions or type(row["survey"]) is not bool:
                raise ProtocolError("expected distinct sites and boolean survey facilities")
            positions.add(pos)
    elif d.get("operation") == "transfer":
        _fields(d, {"operation", "source", "destination", "units", "move", "owner_filter", "same_site",
                    "source_items", "destination_items"})
        units = d["units"]
        if not isinstance(units, list) or not 1 <= len(units) <= 12:
            raise ProtocolError("expected one to twelve vehicles")
        for unit in units:
            _fields(unit, {"owner", "design", "morale"})
            _integer(unit["owner"], 0, 7, "owner")
            _integer(unit["design"], 0, len(DESIGNS) - 1, "design")
            _integer(unit["morale"], 0, 6, "morale")
        for key in ("source", "destination"):
            if not isinstance(d[key], list):
                raise ProtocolError("expected a list of vehicle slots")
            for slot in d[key]:
                _integer(slot, 0, len(units) - 1, "slot")
        if sorted(d["source"] + d["destination"]) != list(range(len(units))):
            raise ProtocolError("stack lists must partition the occupied vehicle slots")
        _integer(d["move"], 0, len(units) - 1, "move")
        if d["move"] not in d["source"]:
            raise ProtocolError("selected vehicle must be on the source tile")
        if type(d["same_site"]) is not bool:
            raise ProtocolError("same_site must be boolean")
        for key in ("source_items", "destination_items"):
            _integer(d[key], 0, 0xFFFFFFFF, key)
            if d[key] & 2:
                raise ProtocolError("the stack fixture supplies tile occupancy")
        _integer(d["owner_filter"], -1, 7, "owner_filter")
    else:
        raise ProtocolError("unknown stack operation")
    return d


def pack(rt, address, fmt, *values):
    rt.write(address, struct.pack("<" + fmt, *values))


def read(rt, address, fmt):
    fmt = "<" + fmt
    return struct.unpack(fmt, rt.read(address, struct.calcsize(fmt)))


def tile(x, y):
    return TILES + (y * (WIDTH // 2) + x // 2) * TILE_SIZE


def baseline(rt):
    pack(rt, 0x949870, "ii", WIDTH, HEIGHT)
    pack(rt, 0x68FAF0, "i", WIDTH // 2)
    pack(rt, 0x94A30C, "I", TILES)
    rt.write(TILES, bytes(WIDTH // 2 * HEIGHT * TILE_SIZE))
    for index, (triad, offense, armor, abilities, cost, plan, cargo, missile) in enumerate(DESIGNS):
        design = bytearray(52)
        struct.pack_into("<I7B", design, 32, abilities, index, index, index, 1, cargo, cost, plan)
        rt.write(PROTOTYPES + (1 + index) * 52, bytes(design))
        pack(rt, 0x94A379 + index * 144, "B", triad)
        pack(rt, 0x94A37D + index * 144, "B", missile)
        pack(rt, 0x94AE68 + index * 16, "b", offense)
        pack(rt, 0x94F280 + index * 16, "b", armor)
    rt.snapshot()


def sensor(rt, d):
    pack(rt, 0x94988C, "i", d["flat"])
    pack(rt, 0x9A64CC, "i", len(d["bases"]))
    pack(rt, 0x90EA04, "i", -1)
    pack(rt, tile(d["x"], d["y"]) + 8, "I", d["items"])
    for i, site in enumerate(d["bases"]):
        base = bytearray(308)
        struct.pack_into("<hh", base, 0, site["x"], site["y"])
        base[4] = i % 7 + 1
        base[140 + 41 // 8] = 2 if site["survey"] else 0
        rt.write(BASES + 308 * i, bytes(base))
    result = rt.cdecl(SENSOR, d["x"], d["y"])
    return {"sensor_source": result, "nearest_distance_cache": read(rt, 0x90EA04, "i")[0]}


def signed(value):
    return struct.unpack("<i", struct.pack("<I", value))[0]


def stack_state(rt, count):
    vehicles = []
    for index in range(count):
        address = VEHICLES + index * 52
        vehicles.append([*read(rt, address, "hh"), *read(rt, address + 48, "hh")])
    tiles = []
    for x, y in SITES:
        address = tile(x, y)
        tiles.append({"head": signed(rt.cdecl(VEH_AT, x, y)), "items": read(rt, address + 8, "I")[0],
                      "occupant_byte": read(rt, address + 2, "B")[0]})
    return {"vehicles": vehicles, "tiles": tiles, "lifted_id": read(rt, 0x9B2280, "i")[0],
            "lifted_origin": [read(rt, 0x9B2278, "i")[0], read(rt, 0x9B2284, "i")[0]]}


def transfer(rt, d):
    units = d["units"]
    pack(rt, 0x9A64C8, "i", len(units))
    for address in (0x9B2280, 0x9B2278, 0x9B2284):
        pack(rt, address, "i", -1)
    for (x, y), name in zip(SITES, ("source", "destination"), strict=True):
        chain = d[name]
        address = tile(x, y)
        pack(rt, address + 8, "I", d[name + "_items"] | (2 if chain else 0))
        owner = units[chain[0]]["owner"] if chain else 15
        pack(rt, address + 2, "B", 0xA0 | owner)
        for pos, index in enumerate(chain):
            unit = units[index]
            vehicle = bytearray(52)
            struct.pack_into("<hh", vehicle, 0, x, y)
            struct.pack_into("<h", vehicle, 10, 1 + unit["design"])
            vehicle[14], vehicle[36] = unit["owner"], unit["morale"]
            before = chain[pos - 1] if pos else -1
            after = chain[pos + 1] if pos + 1 < len(chain) else -1
            struct.pack_into("<hh", vehicle, 48, after, before)
            rt.write(VEHICLES + 52 * index, bytes(vehicle))
    origin = d["move"]
    owner = d["owner_filter"]
    queries = {}
    for key, mode, a, b in (
            ("owner_count", 1, owner, -1), ("land", 3, 0, owner), ("sea", 3, 1, owner),
            ("air", 3, 2, owner), ("offense_sum", 4, owner, -1), ("armor_sum", 5, owner, -1),
            ("artillery_bit", 6, 0x8000, owner), ("clean_reactor_bit", 6, 0x10000, owner),
            ("encryption_bit", 6, 0x1000, owner), ("cost_sum", 7, owner, -1),
            ("transport_balance", 8, owner, -1), ("missile_count", 13, owner, -1)):
        queries[key] = signed(rt.cdecl(STACK_CHECK, origin, mode, a, b, -1))
    initial = stack_state(rt, len(units))
    lifted = rt.cdecl(LIFT, origin)
    after_lift = stack_state(rt, len(units))
    dest = SITES[0] if d["same_site"] else SITES[1]
    dropped = rt.cdecl(DROP, origin, *dest)
    return {"stack_query": queries, "before": initial, "lift_result": lifted, "lifted": after_lift,
            "drop_result": dropped, "dropped": stack_state(rt, len(units))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        validate_case(case)
    rt = UnicornRuntime(args.exe, edition="alien-crossfire")
    import pefile
    import unicorn
    baseline(rt)
    results = []
    operations = {"sensor": sensor, "transfer": transfer, "design": designs.observe, "placement": placements.observe}
    for case in cases:
        rt.restore()
        d = case["input"]
        try:
            output = operations[d["operation"]](rt, d)
        except ProbeError as error:
            raise ProbeError(f"{case['id']}: {error}") from error
        results.append({"id": case["id"], "status": "ok", "output": output})
    write_response({"kind": "original-executable", "name": "smacx-original", "adapter_version": 1,
                    "contract": ALGORITHM, "executable_sha256": rt.executable_sha256,
                    "engine": "unicorn", "engine_version": unicorn.__version__, "pefile_version": pefile.__version__,
                    "adapter_sha256": source_hash(__file__), "runtime_sha256": source_hash(unicorn_runtime.__file__),
                    "sources": {Path(m.__file__).name: source_hash(m.__file__) for m in (designs, placements)},
                    "entries": {"veh_avail": hex(designs.VEH_AVAIL), "is_coast": hex(designs.IS_COAST),
                                "terrain_avail": hex(placements.TERRAIN_AVAIL), "can_terraform": hex(placements.CAN_TERRAFORM),
                                "good_sensor": hex(placements.GOOD_SENSOR), "veh_at": hex(VEH_AT), "stack_check": hex(STACK_CHECK), "veh_lift": hex(LIFT),
                                "veh_drop": hex(DROP), "is_sensor": hex(SENSOR)}}, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProbeError, ProtocolError) as exc:
        sys.exit(f"original stack adapter: {exc}")
