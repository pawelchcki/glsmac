"""Original Former action availability and at-tile AI choices."""

import struct

from original import _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import ProbeError


TERRAIN_AVAIL, CAN_TERRAFORM, GOOD_SENSOR = 0x5BAB40, 0x565320, 0x564EB0
ACTIONS = ("farm", "soil", "mine", "solar", "forest", "road", "magtube", "bunker", "airbase", "sensor",
           "remove_fungus", "plant_fungus", "condenser", "mirror", "borehole", "aquifer", "raise", "lower", "level")
WIDTH, HEIGHT, TILES = 16, 8, 0x700000
SENSORS = {"none": None, "adjacent": (6, 4), "two_away": (4, 4), "far": (0, 0)}
BOUNDS = {"availability": {"action": (0, 18), "owner": (1, 7), "land_tech": (-2, 1),
                           "sea_tech": (-2, 1), "known": (0, 3), "project_owner": (0, 7)},
          "site": {"altitude": (0, 7), "rainfall": (0, 2), "rockiness": (0, 2), "items": (0, 0xFFFFFFFF),
                   "tile_owner": (-1, 2), "surround_owner": (-1, 2)}}


def validate(d):
    mode = d.get("mode")
    if type(mode) is not str or mode not in BOUNDS:
        raise ProtocolError("unknown placement mode")
    switches = ("no_terraform",) if mode == "availability" else ("knows_tech",)
    _fields(d, {"operation", "mode", *BOUNDS[mode], *switches} | ({"sensor"} if mode == "site" else set()))
    if d["operation"] != "placement":
        raise ProtocolError("expected placement operation")
    for key, limits in BOUNDS[mode].items():
        _integer(d[key], *limits, key)
    if any(type(d[key]) is not bool for key in switches):
        raise ProtocolError("expected boolean placement switch")
    if mode == "site":
        if type(d["sensor"]) is not str or d["sensor"] not in SENSORS:
            raise ProtocolError("unknown nearby sensor location")
        if d["tile_owner"] == 0 or d["surround_owner"] == 0 or d["items"] & 3:
            raise ProtocolError("expected an unoccupied site with playable or unclaimed territory")
    return d


def pack(rt, address, fmt, *values):
    rt.write(address, struct.pack("<" + fmt, *values))


def techs(rt, owner, mask):
    for tech in (0, 1):
        pack(rt, 0x94F37C + 44 * tech, "ii", -1, -1)
        pack(rt, 0x9A6670 + tech, "B", 1 << owner if mask & (1 << tech) else 0)


def predicate(value):
    if value not in (0, 1):
        raise ProbeError("unexpected terraform predicate return")
    return bool(value)


def observe(rt, d):
    if d["mode"] == "availability":
        query = d["action"]
        pack(rt, 0x691880 + 32 * query, "ii", d["land_tech"], d["sea_tech"])
        pack(rt, 0x9A651C, "i", 0 if d["project_owner"] else -1)
        pack(rt, 0x97D044, "B", d["project_owner"])
        pack(rt, 0x9A649C, "I", 0x800000 if d["no_terraform"] else 0)
        techs(rt, d["owner"], d["known"])
        return {key: predicate(rt.cdecl(TERRAIN_AVAIL, query, sea, d["owner"]))
                for sea, key in enumerate(("land_available", "sea_available"))}

    # All sites use owner slot 1 as the querying faction. No bases, vehicles,
    # resource scattering, projects or diplomacy records are active.
    for address, value in ((0x949870, WIDTH), (0x949874, HEIGHT), (0x68FAF0, WIDTH // 2),
                           (0x94A30C, TILES), (0x949878, 0), (0x94988C, 1), (0x9A64CC, 0),
                           (0x9A64E8, 0), (0x9A64C0, 0), (0x9A649C, 0), (0x949774, 0),
                           (0x9A6488, 1), (0x9A6614, -1), (0x90EA04, -1)):
        pack(rt, address, "i", value)
    rt.write(0x9A6514, b"\xff" * (4 * 64))
    rt.write(0x96C9E0 + 0x20CC, bytes(0x20CC))
    for action in range(19):
        pack(rt, 0x691880 + 32 * action, "ii", 0, 0)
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
