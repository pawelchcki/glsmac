"""Measure the original repair phase and monolith encounter at pre-UI checkpoints."""

import struct

from combat.trace_runner import run_adapter
from economy.blocks import Blocks
from original import FACTION_STRIDE, STACK_BASE, _integer
from protocol import ProtocolError, _fields
from units_facilities.checkpoints import run_until_first


ALGORITHM = "units_facilities.repair.v1"
REPAIR = ("repair_phase through pre-message-pump checkpoint", 0x00526030, 0x0052679D)
MONOLITH = ("monolith through healing decision", 0x0057A050, 0x0057A653)
REPAIR_HELPERS = (
    ("whose_territory", 0x004E3EF0, 0x004E3F9D),
    ("base_at", 0x004E3A50, 0x004E3B7F),
    ("breed_mod", 0x004E65C0, 0x004E673D),
    ("facility bitfield", 0x0050BA00, 0x0050BA27),
    ("veh_cargo", 0x005C1760, 0x005C17C4),
)
GOAL_CHECK = ("del_site", 0x00579E70, 0x00579F73)
FUNCTIONS = (REPAIR, *REPAIR_HELPERS, MONOLITH, GOAL_CHECK)
VEHICLES = 0x00952828
PROTOTYPES = 0x009AB868
BASES = 0x0097D040
MAP_TILES = 0x009F0000
DEPLOYED = 0x0096CD44 + FACTION_STRIDE  # faction 1 ODP deployment counter
# Prototype ID, chassis ID, triad, signed offense in the synthetic design.
UNITS = {
    "land": (64, 0, 0, 1), "sea": (65, 3, 1, 1), "air": (66, 5, 2, 1),
    "worms": (8, 0, 0, -1), "isle": (9, 3, 1, -1), "locusts": (10, 5, 2, -1),
    "colony": (0, 0, 0, 0), "ogre1": (16, 0, 0, 1),
    "ogre2": (17, 0, 0, 1), "ogre3": (18, 0, 0, 1),
}
FACILITIES = {"none": 0, "biology_lab": 9, "command_center": 27, "naval_yard": 28,
              "aerospace_complex": 29, "bioenhancement_center": 30, "centauri_preserve": 31,
              "temple_of_planet": 32, "brood_pit": 35}
PROJECTS = {"command_nexus": 0x009A6518, "maritime_control_center": 0x009A653C,
            "cloudbase_academy": 0x009A65A0, "xenoempathy_dome": 0x009A6534,
            "pholus_mutagen": 0x009A6554, "voice_of_planet": 0x009A6590,
            "nano_factory": 0x009A656C, "cyborg_factory": 0x009A6558}
SITES = {"open": 0, "fungus": 0x20, "deep_fungus": 0x20, "bunker": 0x800,
         "airbase": 0x40000, "monolith": 0x2000, "base": 1, "rioting_base": 1}
MONOLITH_STOPS = {
    0x0057A121: "before_unit_skip",  # noncombat repair
    0x0057A277: "before_unit_skip",  # armed design with the always-inspect preference
    0x0057A407: "before_upgrade",  # healthy combat unit
    0x0057A652: "encounter_exit",
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported repair contract")
    v = case["input"]
    _fields(v, {"action", "unit", "reactor", "damage", "sentry"}, {
        "site", "friendly", "facility", "project", "host", "moved", "prior_upgrade", "multiplayer_active"})
    common = {"action", "unit", "reactor", "damage", "sentry"}
    if v["action"] == "repair_phase":
        _fields(v, common | {"site", "friendly", "facility", "project", "host", "moved"})
        if v["site"] not in tuple(SITES) or v["facility"] not in tuple(FACILITIES):
            raise ProtocolError("invalid repair site or facility")
        if v["site"] not in ("base", "rioting_base") and v["facility"] != "none":
            raise ProtocolError("a local facility requires a base")
        if v["project"] not in ("none", *PROJECTS) or v["host"] not in ("absent", "own", "rival"):
            raise ProtocolError("invalid project or host")
        if (v["project"] == "none") != (v["host"] == "absent"):
            raise ProtocolError("a selected project requires a host")
        flags = ("sentry", "friendly", "moved")
    elif v["action"] == "monolith":
        _fields(v, common | {"prior_upgrade", "multiplayer_active"})
        flags = ("sentry", "prior_upgrade", "multiplayer_active")
    else:
        raise ProtocolError("unknown repair action")
    if v["unit"] not in tuple(UNITS) or any(type(v[k]) is not bool for k in flags):
        raise ProtocolError("invalid unit or boolean control")
    _integer(v["reactor"], 1, 4, "reactor")
    _integer(v["damage"], 0, 10 * v["reactor"] - 1, "damage")
    return v


def i32(value):
    return struct.pack("<i", value)


def vehicle(owner, unit_id, damage, state, sentry, pos):
    record = bytearray(52)
    struct.pack_into("<hhIHh", record, 0, *pos, state, 0x1000, unit_id)
    record[14] = owner
    record[16:18] = bytes((damage, int(sentry)))
    record[40] = 3  # previous moves spent
    record[42] = 2  # iteration counter
    struct.pack_into("<hhh", record, 46, -1, -1, -1)
    return bytes(record)


def fixture(v):
    unit, chassis, triad, offense = UNITS[v["unit"]]
    state = int(v.get("moved", False)) * 4 | int(v.get("prior_upgrade", False)) * 0x100
    subject = vehicle(1, unit, v["damage"], state, v["sentry"], (2, 0))
    rival = vehicle(2, 2, 7, 4, True, (0, 2))
    prototype = bytearray(52)
    prototype[36:40] = bytes((chassis, 0, 0, v["reactor"]))
    controls = [
        (VEHICLES, subject), (VEHICLES + 52, rival), (PROTOTYPES + unit * 52, bytes(prototype)),
        (0x0094A379 + chassis * 144, bytes([triad])), (0x0094AE68, bytes([offense & 255])),
    ]
    if v["action"] == "monolith":
        # Owner is the viewing player. The preference suppresses the monolith
        # prompt. Empty AI site records for all factions have type -1.
        controls += [(0x00939284, i32(1)), (0x0093F660, i32(int(v["multiplayer_active"]))),
                     (0x009A6494, i32(0x800)), (0x009A64E8, i32(2))]
        for owner in range(1, 8):
            controls.append((0x0096E88C + FACTION_STRIDE * owner, (i32(-1) + bytes(12)) * 25))
        return controls

    site = v["site"]
    tile = bytearray(44)
    tile[0] = 0x20 if site == "deep_fungus" else (0x40 if triad == 1 else 0x60)
    tile[2] = 1
    tile[7] = 1 if v["friendly"] else 0xff
    struct.pack_into("<I", tile, 8, SITES[site])
    # Base zero shares the unit square only in base cases. Project hosts
    # occupy separate slots and tiles regardless of where the unit stands.
    bases = bytearray(308 * 3)
    positions = ((2, 0) if site in ("base", "rioting_base") else (0, 0), (1, 1), (3, 1))
    for slot, owner in enumerate((1, 1, 2)):
        x, y = positions[slot]
        struct.pack_into("<hhB", bases, slot * 308, x, y, owner)
    bases[48] = 2 if site == "rioting_base" else 0
    facility = FACILITIES[v["facility"]]
    if facility:
        bases[140 + facility // 8] |= 1 << (facility % 8)
    controls += [
        (0x009A64C8, struct.pack("<ii", 2, 3)), (0x009A64D4, i32(1)),
        (0x00949870, struct.pack("<ii", 4, 4)), (0x0068FAF0, i32(2)),
        (0x0094A30C, i32(MAP_TILES)), (MAP_TILES + 44, bytes(tile)), (BASES, bytes(bases)),
        (0x00939284, i32(7)), (0x009A64E8, i32(2)), (DEPLOYED, i32(3)),
    ]
    for name, address in PROJECTS.items():
        host = {"own": 1, "rival": 2, "absent": -1}[v["host"]] if v["project"] == name else -1
        controls.append((address, i32(host)))
    return controls


def vehicle_output(raw):
    return {"owner": raw[14], "damage": raw[16], "order": raw[17],
            "state": struct.unpack_from("<I", raw, 4)[0],
            "flags": struct.unpack_from("<H", raw, 8)[0],
            "moves_spent": raw[40], "iterations": raw[42]}


def observe(oracle, v):
    controls = fixture(v)
    if v["action"] == "repair_phase":
        entry, functions = REPAIR[1], (REPAIR, *REPAIR_HELPERS)
        stops = {REPAIR[2]: "before_message_pump"}
        writable = [(VEHICLES + a, VEHICLES + b) for a, b in ((4, 10), (16, 18), (40, 41), (42, 43))]
        writable.append((DEPLOYED, DEPLOYED + 4))
        argument = 1
    else:
        entry, functions, stops = MONOLITH[1], (MONOLITH, GOAL_CHECK), MONOLITH_STOPS
        writable = [(VEHICLES + 4, VEHICLES + 8), (VEHICLES + 16, VEHICLES + 17)]
        argument = 0
    # Reserve only the stack frame space needed by the two original call paths.
    stack = bytearray(1024)
    sp = STACK_BASE + len(stack) - 16
    struct.pack_into("<II", stack, len(stack) - 16, 0, argument)
    controls.append((STACK_BASE, stack))
    writable.extend(((STACK_BASE, sp), (sp + 4, sp + 8)))
    machine = Blocks(oracle.image, [f[1:] for f in functions], controls, writable)
    if v["action"] == "repair_phase":
        machine.run(entry, REPAIR[2], {"esp": sp})
        checkpoint = stops[REPAIR[2]]
    else:
        checkpoint = stops[run_until_first(machine, entry, stops, {"esp": sp})]
    output = {"checkpoint": checkpoint,
              "unit": vehicle_output(machine.read(VEHICLES, 52)),
              "rival": vehicle_output(machine.read(VEHICLES + 52, 52))}
    if v["action"] == "repair_phase":
        output["odp_deployed"] = machine.i32(DEPLOYED)
    return output


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
