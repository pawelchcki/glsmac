"""Measure linked vehicle stacks, tile transfers and sensor sources in Classic SMAC."""

import argparse
from pathlib import Path
import struct
import sys

from base_lifecycle import runtime as segment_runtime
from combat.trace_runner import source_hash
from classic_smac import combat as layout
from classic_smac_events import stack_sites
from planet_events import stacks_original as contract
from planet_events.stacks_original import ALGORITHM, DESIGNS, HEIGHT, SITES, TILE_SIZE, WIDTH, pack, read, signed
from protocol import ProtocolError, load_request, write_response
import unicorn_runtime
from unicorn_runtime import ProbeError

VEH_AT, STACK_CHECK = 0x5D7FE0, 0x5D0C40
LIFT, DROP = 0x5D80F0, 0x5D81D0
# good_sensor tests the tile inline. These are the bounds and the two
# destinations of its branch, before the territory or base search.
SENSOR_TILE, SENSOR_BRANCH = 0x57B537, 0x57B556
SENSOR_PRESENT, SENSOR_ABSENT = 0x57B558, 0x57B575
LIFTED_ID, LIFTED_X, LIFTED_Y = 0x9BA764, 0x9BA76C, 0x9BA768
TILES, BASES = stack_sites.TILES, stack_sites.BASE
VEHICLES, PROTOTYPES = layout.VEHICLES, layout.PROTOTYPES


def tile(x, y):
    return TILES + (y * (WIDTH // 2) + x // 2) * TILE_SIZE


def baseline(rt):
    pack(rt, layout.MAP_DIMENSIONS, "ii", WIDTH, HEIGHT)
    pack(rt, layout.MAP_HALF_WIDTH, "i", WIDTH // 2)
    pack(rt, layout.MAP_POINTER, "I", TILES)
    rt.write(TILES, bytes(WIDTH // 2 * HEIGHT * TILE_SIZE))
    for index, (triad, offense, armor, abilities, cost, plan, cargo, missile) in enumerate(DESIGNS):
        design = bytearray(52)
        struct.pack_into("<I7B", design, 32, abilities, index, index, index, 1, cargo, cost, plan)
        rt.write(PROTOTYPES + (1 + index) * 52, bytes(design))
        pack(rt, layout.CHASSIS_TRIAD + index * 144, "B", triad)
        pack(rt, layout.INFANTRY_CHASSIS_MISSILE + index * 144, "B", missile)
        pack(rt, layout.WEAPON_OFFENSE + index * 16, "b", offense)
        pack(rt, layout.ARMOR_DEFENSE + index * 16, "b", armor)
    rt.snapshot()


def sensor(rt, d):
    pack(rt, 0x9B8B14, "i", d["flat"])
    pack(rt, 0x959FD4, "i", len(d["bases"]))
    pack(rt, 0x91871C, "i", -1)
    pack(rt, tile(d["x"], d["y"]) + 8, "I", d["items"])
    for i, site in enumerate(d["bases"]):
        base = bytearray(layout.BASE_STRIDE)
        struct.pack_into("<hh", base, 0, site["x"], site["y"])
        base[4] = i % 7 + 1
        rt.write(BASES + layout.BASE_STRIDE * i, bytes(base))
    # Classic has no Survey Pod facility. Its own branch observes the tile
    # source even with a base on this site.
    target = rt.segment(SENSOR_TILE, (SENSOR_PRESENT, SENSOR_ABSENT),
                        registers={"EBP": d["x"], "EBX": d["y"]}, instruction_limit=20)
    result = int(target == SENSOR_PRESENT)
    return {"sensor_source": result, "nearest_distance_cache": read(rt, 0x91871C, "i")[0]}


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
    return {"vehicles": vehicles, "tiles": tiles, "lifted_id": read(rt, LIFTED_ID, "i")[0],
            "lifted_origin": [read(rt, LIFTED_X, "i")[0], read(rt, LIFTED_Y, "i")[0]]}


def transfer(rt, d):
    units = d["units"]
    pack(rt, 0x959FD0, "i", len(units))
    for address in (LIFTED_ID, LIFTED_X, LIFTED_Y):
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
        contract.validate_case(case)
    rt = segment_runtime.BaseRuntime(args.exe, edition="classic")
    import pefile
    import unicorn
    baseline(rt)
    results = []
    operations = {"sensor": sensor, "transfer": transfer, "design": stack_sites.design, "placement": stack_sites.placement}
    for case in cases:
        rt.restore()
        d = case["input"]
        try:
            output = operations[d["operation"]](rt, d)
        except ProbeError as error:
            raise ProbeError(f"{case['id']}: {error}") from error
        results.append({"id": case["id"], "status": "ok", "output": output})
    write_response({"kind": "original-executable", "name": "smac-gog-classic", "adapter_version": 1,
                    "contract": ALGORITHM, "executable_sha256": rt.executable_sha256,
                    "engine": "unicorn", "engine_version": unicorn.__version__, "pefile_version": pefile.__version__,
                    "adapter_sha256": source_hash(__file__), "runtime_sha256": source_hash(unicorn_runtime.__file__),
                    "sources": {Path(m.__file__).name: source_hash(m.__file__) for m in (stack_sites, contract, layout, segment_runtime)},
                    "entries": {"veh_avail": hex(stack_sites.VEH_AVAIL), "is_coast": hex(stack_sites.IS_COAST),
                                "terrain_avail": hex(stack_sites.TERRAIN_AVAIL), "can_terraform": hex(stack_sites.CAN_TERRAFORM),
                                "good_sensor": hex(stack_sites.GOOD_SENSOR), "veh_at": hex(VEH_AT), "stack_check": hex(STACK_CHECK), "veh_lift": hex(LIFT),
                                "veh_drop": hex(DROP), "sensor_tile_branch": hex(SENSOR_BRANCH)}}, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProbeError, ProtocolError) as exc:
        sys.exit(f"original stack adapter: {exc}")
