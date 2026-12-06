"""Classic fixture layouts for coastal designs and Former actions."""
import struct

from classic_smac import combat as layout
from classic_smac.core import FACTIONS, TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from planet_events.placements import HEIGHT, SENSORS, WIDTH, pack, predicate
from unicorn_runtime import STACK_BASE

VEH_AVAIL, IS_COAST = 0x5D1EB0, 0x4FA2E0
TERRAIN_AVAIL, CAN_TERRAFORM, GOOD_SENSOR = 0x5D1FE0, 0x57B8F0, 0x57B450
TILES, BASE = STACK_BASE, 0x96F1B0
ACTION_PREREQS = 0x6AFD08
RULES = 0x959FA4


def design(rt, d):
    design = bytearray(52)
    chassis = 3
    struct.pack_into("<IBBB", design, 32, d["ability_bits"], chassis, d["weapon"], d["armor"])
    design[42], design[44], design[48] = d["plan"], d["obsolete"], int(d["active"])
    struct.pack_into("<h", design, 50, d["tech"])
    rt.write(layout.PROTOTYPES + 52 * d["slot"], bytes(design))
    rt.write(layout.CHASSIS_TRIAD + 144 * chassis, bytes([d["triad"]]))
    rt.write(RULES, struct.pack("<I", 0x400000 if d["no_colonies"] else 0))
    if 0 <= d["tech"] <= 87:
        rt.write(TECH_TABLE + 36 + TECH_STRIDE * d["tech"], struct.pack("<ii", d["prereq_a"], d["prereq_b"]))
        rt.write(TECH_OWNERS + d["tech"], bytes([d["tech_owners"]]))

    coast = None
    if d["use_base"]:
        rt.write(layout.MAP_DIMENSIONS, struct.pack("<ii", 8, 8))
        rt.write(layout.MAP_HALF_WIDTH, struct.pack("<i", 4))
        rt.write(0x9B8B14, struct.pack("<i", d["flat"]))
        rt.write(layout.MAP_POINTER, struct.pack("<I", TILES))
        tiles = bytearray(32 * 44)
        for i in range(32):
            tiles[44 * i] = 0x40 if d["sea_tiles"] & (1 << i) else 0x60
        rt.write(TILES, bytes(tiles))
        rt.write(BASE, struct.pack("<hhB", d["base_x"], d["base_y"], d["faction"]))
        coast = rt.cdecl(IS_COAST, d["base_x"], d["base_y"], 0)
    available = rt.cdecl(VEH_AVAIL, d["slot"], d["faction"], 0 if d["use_base"] else -1)
    return {"available": predicate(available), "coast_index": coast}


def techs(rt, owner, mask):
    for tech in (0, 1):
        pack(rt, TECH_TABLE + 36 + TECH_STRIDE * tech, "ii", -1, -1)
        pack(rt, TECH_OWNERS + tech, "B", 1 << owner if mask & (1 << tech) else 0)


def placement(rt, d):
    if d["mode"] == "availability":
        query = d["action"]
        pack(rt, ACTION_PREREQS + 32 * query, "ii", d["land_tech"], d["sea_tech"])
        pack(rt, 0x95A024, "i", 0 if d["project_owner"] else -1)
        pack(rt, layout.BASE_OWNER, "B", d["project_owner"])
        pack(rt, RULES, "I", 0x800000 if d["no_terraform"] else 0)
        techs(rt, d["owner"], d["known"])
        return {key: predicate(rt.cdecl(TERRAIN_AVAIL, query, sea, d["owner"]))
                for sea, key in enumerate(("land_available", "sea_available"))}

    # All sites use owner slot 1 as the querying faction. No bases, vehicles,
    # resource scattering, projects or diplomacy records are active.
    for address, value in ((layout.MAP_DIMENSIONS, WIDTH), (layout.MAP_DIMENSIONS + 4, HEIGHT), (layout.MAP_HALF_WIDTH, WIDTH // 2),
                           (layout.MAP_POINTER, TILES), (0x9B8B00, 0), (0x9B8B14, 1), (0x959FD4, 0),
                           (0x959FF0, 0), (0x959FC8, 0), (RULES, 0), (0x9BA464, 0),
                           (0x95A0A0, -1), (0x91871C, -1)):
        pack(rt, address, "i", value)
    rt.write(0x95A01C, b"\xff" * (4 * 33))
    rt.write(FACTIONS + layout.FACTION_STRIDE, bytes(layout.FACTION_STRIDE))
    for action in range(19):
        pack(rt, ACTION_PREREQS + 32 * action, "ii", 0, 0)
    techs(rt, 1, int(d["knows_tech"]))

    tile = bytearray(44)
    tile[0], tile[2], tile[7] = 3 << 5, 15, d["surround_owner"] & 255
    world = tile * (WIDTH * HEIGHT // 2)
    neighbor = SENSORS[d["sensor"]]
    if neighbor is not None:
        x, y = neighbor
        source = 44 * (y * (WIDTH // 2) + x // 2)
        world[source + 7] = 1
        struct.pack_into("<I", world, source + 8, 0x80000000)
    center = 44 * (4 * (WIDTH // 2) + 4)
    world[center] = (d["altitude"] << 5) | (d["rainfall"] << 3)
    world[center + 5] = d["rockiness"] << 6
    world[center + 7] = d["tile_owner"] & 255
    struct.pack_into("<I", world, center + 8, d["items"])
    rt.write(TILES, bytes(world))
    choice = rt.cdecl(CAN_TERRAFORM, 1, 8, 4, 0, -1)
    return {"former_choice_code": choice, "good_sensor": predicate(rt.cdecl(GOOD_SENSOR, 1, 8, 4))}
