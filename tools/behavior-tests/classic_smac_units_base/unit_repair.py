"""Observe Classic faction repair and monolith decisions on synthetic vehicles."""
import struct

from classic_smac import combat as layout
from classic_smac.core import HUMAN_MASK, word
from economy.blocks import Blocks
from original import STACK_BASE
from units_facilities.checkpoints import run_until_first
from units_facilities.repair_original import ALGORITHM, FACILITIES, SITES, UNITS, vehicle, vehicle_output

from .unit_mobility import CARGO

REPAIR = ("repair_phase before message pump", 0x53A950, 0x53B0D6)
MONOLITH = ("monolith healing decision", 0x58FF20, 0x5904F9)
REPAIR_HELPERS = (("whose_territory", 0x4F97A0, 0x4F9851),
                  layout.BASIC_DEPENDENCIES[0], layout.BREED, layout.FACILITY_BIT, CARGO)
GOAL_CHECK = ("del_site", 0x58FD50, 0x58FE48)
FUNCTIONS = (REPAIR, *REPAIR_HELPERS, MONOLITH, GOAL_CHECK)
VEHICLES = layout.VEHICLES
PROTOTYPES = layout.PROTOTYPES
BASES = layout.BASE_OWNER - 4
MAP_TILES = 0x9F0000
DEPLOYED = 0x95D50C + layout.FACTION_STRIDE
PROJECTS = {name: layout.PROJECT_SLOTS[name] for name in (
    "command_nexus", "maritime_control_center", "xenoempathy_dome",
    "pholus_mutagen", "voice_of_planet", "cyborg_factory")}
PROJECTS["nano_factory"] = 0x95A074
MONOLITH_STOPS = {0x58FFCF: "before_unit_skip", 0x59010D: "before_unit_skip",
                  0x590294: "before_upgrade", 0x5904F8: "encounter_exit"}


def fixture(v):
    unit, chassis, triad, offense = UNITS[v["unit"]]
    state = int(v.get("moved", False)) * 4 | int(v.get("prior_upgrade", False)) * 0x100
    subject = vehicle(1, unit, v["damage"], state, v["sentry"], (2, 0))
    rival = vehicle(2, 2, 7, 4, True, (0, 2))
    prototype = bytearray(52)
    prototype[36:40] = bytes((chassis, 0, 0, v["reactor"]))
    controls = [
        (VEHICLES, subject), (VEHICLES + 52, rival), (PROTOTYPES + unit * 52, bytes(prototype)),
        (layout.CHASSIS_TRIAD + chassis * 144, bytes([triad])), (layout.WEAPON_OFFENSE, bytes([offense & 255])),
    ]
    if v["action"] == "monolith":
        # Owner is the viewing player. The preference suppresses the monolith
        # prompt. Empty AI site records for all factions have type -1.
        controls += [(0x9430D4, word(1)), (0x949308, word(int(v["multiplayer_active"]))),
                     (0x959F9C, word(0x800)), (HUMAN_MASK, word(2))]
        for owner in range(1, 8):
            controls.append((0x95F050 + layout.FACTION_STRIDE * owner, (word(-1) + bytes(12)) * 25))
        return controls

    site = v["site"]
    tile = bytearray(44)
    tile[0] = 0x20 if site == "deep_fungus" else (0x40 if triad == 1 else 0x60)
    tile[2] = 1
    tile[7] = 1 if v["friendly"] else 0xff
    struct.pack_into("<I", tile, 8, SITES[site])
    # Base zero shares the unit square only in base cases. Project hosts
    # occupy separate slots and tiles regardless of where the unit stands.
    bases = bytearray(layout.BASE_STRIDE * 3)
    positions = ((2, 0) if site in ("base", "rioting_base") else (0, 0), (1, 1), (3, 1))
    for slot, owner in enumerate((1, 1, 2)):
        x, y = positions[slot]
        struct.pack_into("<hhB", bases, slot * layout.BASE_STRIDE, x, y, owner)
    bases[48] = 2 if site == "rioting_base" else 0
    facility = FACILITIES[v["facility"]]
    if facility:
        bases[140 + facility // 8] |= 1 << (facility % 8)
    controls += [
        (0x959FD0, struct.pack("<ii", 2, 3)), (0x959FDC, word(1)),
        (layout.MAP_DIMENSIONS, struct.pack("<ii", 4, 4)), (layout.MAP_HALF_WIDTH, word(2)),
        (layout.MAP_POINTER, word(MAP_TILES)), (MAP_TILES + 44, bytes(tile)), (BASES, bytes(bases)),
        (0x9430D4, word(7)), (HUMAN_MASK, word(2)), (DEPLOYED, word(3)),
    ]
    for name, address in PROJECTS.items():
        host = {"own": 1, "rival": 2, "absent": -1}[v["host"]] if v["project"] == name else -1
        controls.append((address, word(host)))
    return controls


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
