"""Observe Classic movement, carrying capacity, aircraft endurance and drop radius."""
import struct

from classic_smac import combat as layout
from classic_smac.core import TECH_OWNERS, TECH_STRIDE, TECH_TABLE, HUMAN_MASK
from classic_smac_deep.interception import CARRIER_SWITCH_ENTRY
from economy.blocks import Blocks
from original import IMAGE_BASE, STACK_BASE
from units_facilities.checkpoints import run_until_first
from units_facilities.mobility_original import ALGORITHM, TRIADS, ability_mask, word


PROTOTYPE_SPEED = ("speed_proto", 0x5D9400, 0x5D9527)
SPEED = ("speed", 0x5D9530, 0x5D9730)
TRANSPORT = ("transport_val", 0x592EC0, 0x592F05)
CARGO = ("veh_cargo", 0x5D9730, 0x5D978A)
DROP_RANGE = ("drop_range", 0x515030, 0x515089)
ABILITY = ("has_abil", 0x5D6310, 0x5D6330)
MORALE = layout.BASIC_DEPENDENCIES[1]
HAS_TECH = ("has_tech", 0x5D17B0, 0x5D1815)
TURN_AIR = ("turn_upkeep first aircraft", 0x53A530, 0x53A72A)
TURN_INCREMENT = ("turn_upkeep flight-turn increment", 0x53A7A8, 0x53A7B9)
ORDER_AIR = ("order_veh arrival tile", 0x5ADCC7, 0x5ADD43)
ORDER_SITE = ("order_veh stack and fuel decision", 0x5B04BD, 0x5B0725)
ORDER_CONTINUE = ("order_veh continuation", 0x5B09D0, 0x5B09D5)
STACK_CHECK = ("stack_check (carrier ability)", 0x5D0C40, 0x5D1262)
RANGE = ("range", 0x429660, 0x42967D)
FUNCTIONS = (PROTOTYPE_SPEED, SPEED, TRANSPORT, CARGO, DROP_RANGE, ABILITY, MORALE, HAS_TECH,
             TURN_AIR, TURN_INCREMENT, ORDER_AIR, ORDER_SITE, ORDER_CONTINUE, STACK_CHECK, RANGE)
TURN_STOPS = {0x53A729: "next_vehicle", 0x53A7B8: "incremented_before_return",
              0x53A721: "before_vehicle_destruction"}
ORDER_STOPS = {0x5B0660: "refuelled_before_skip", 0x5B0720: "before_home_order",
               0x5B09D0: "continue_order"}

VEHICLE = layout.VEHICLES
DESIGNS = layout.PROTOTYPES
CHASSIS = layout.CHASSIS_TRIAD - 73
WEAPON = layout.WEAPON_OFFENSE - 8
ROAD_RATE = 0x9BA428
MARITIME = layout.PROJECT_SLOTS["maritime_control_center"]


def project(address, host, owner):
    return [(address, word(-1))] if owner is None else [
        (address, word(host)), (layout.BASE_OWNER + layout.BASE_STRIDE * host, bytes([owner])),
    ]


def observe_speed(oracle, v):
    design = DESIGNS + 52 * v["design"]
    faction = v["faction"]
    chassis = v["chassis"]
    vehicle = bytearray(52)
    struct.pack_into("<h", vehicle, 10, v["design"])
    vehicle[14], vehicle[16], vehicle[36] = faction, v["damage"], v["morale"]
    struct.pack_into("<h", vehicle, 46, -1)  # no home base
    fixture = [
        (VEHICLE, bytes(vehicle)),
        (design + 32, word(ability_mask(v))), (design + 36, bytes((chassis, 0, 0, v["reactor"]))),
        (design + 42, bytes([0])),  # conventional plan
        (CHASSIS + chassis * 144 + 72, bytes((v["chassis_speed"], TRIADS[chassis]))),
        (WEAPON + 8, struct.pack("<bBB", -1 if v["psi_offense"] else 1, 0, 7 if v["transport_mode"] else 0)),
        (ROAD_RATE, word(v["road_rate"])), (layout.SOCIAL_MORALE + faction * layout.FACTION_STRIDE, word(0)),
        (layout.FACTION_RULE_MORALE + faction * layout.FACTION_RULE_STRIDE, word(0)),
        (layout.FACTION_RULE_FLAGS + faction * layout.FACTION_RULE_STRIDE, word(0)),
    ]
    fixture.extend(project(MARITIME, 2, v["maritime_owner"]))
    prototype = oracle.execute(ALGORITHM, (v["design"],), fixture, function=PROTOTYPE_SPEED,
                               dependencies=(ABILITY[1:],))
    values = {"prototype_subunits": prototype}
    for flag, key in ((0, "vehicle_subunits"), (1, "vehicle_without_elite_subunits")):
        values[key] = oracle.execute(ALGORITHM, (0, flag), fixture, function=SPEED,
                                     dependencies=(PROTOTYPE_SPEED[1:], ABILITY[1:], MORALE[1:]),
                                     allow_argument_writes=True)
    return values


def observe_fuel(oracle, v):
    # A two-vehicle roster, owner 1. Slot 1 is the first aircraft scanned by
    # turn_upkeep. On stacked tiles, slot 0 is its immediate stack predecessor.
    is_stacked = v["site"] in ("carrier", "escort")
    vehicles = bytearray(2 * 52)
    for slot, design, x in ((0, 65, 2 if is_stacked else 0), (1, 64, 2)):
        offset = 52 * slot
        struct.pack_into("<hh", vehicles, offset, x, 0)
        struct.pack_into("<h", vehicles, offset + 10, design)
        vehicles[offset + 14] = 1
        struct.pack_into("<hhh", vehicles, offset + 46, -1,
                         1 if slot == 0 and is_stacked else -1,
                         0 if slot == 1 and is_stacked else -1)
    actor = VEHICLE + 52
    vehicles[52 + 16], vehicles[52 + 36] = v["damage"], 3
    vehicles[52 + 37], vehicles[52 + 40] = v["movement_turns"], v["moves_spent"]
    chassis = v["chassis"]
    tiles_addr = 0x009F0000
    tiles = bytearray(44 * 8)
    tiles[44] = 0x20 if is_stacked else 0x60
    tiles[46] = 1
    items = {"base": 1, "airbase": 0x40000}.get(v["site"], 0)
    struct.pack_into("<I", tiles, 44 + 8, 2 | items)

    frame = STACK_BASE + 0x200
    stack = bytearray(0x5800)
    # order_veh's active vehicle id, owner mask, and destination (2, 0).
    for offset, value in ((0x5434, 1), (0x20, 1), (0x3C, 2), (0x28, 2), (0x24, 0)):
        struct.pack_into("<i", stack, frame - STACK_BASE + offset, value)
    # Map only the entry in the verified PE's original stack_check jump table
    # that the caller requests. No dispatch destination is supplied by Python.
    table_entry = CARRIER_SWITCH_ENTRY
    design = DESIGNS + 64 * 52
    ship = DESIGNS + 65 * 52
    fixture = [
        (STACK_BASE, stack), (VEHICLE, vehicles), (0x959FD0, word(2)),
        (layout.MAP_HALF_WIDTH, word(2)), (layout.MAP_POINTER, word(tiles_addr)), (tiles_addr, tiles),
        (design + 32, word(0)), (design + 36, bytes((chassis, 0, 0, v["reactor"]))),
        (design + 42, bytes(1)), (ship + 32, word(0x80 if v["site"] == "carrier" else 0)),
        (ship + 36, bytes((4, 0, 0, 1))),
        (CHASSIS + chassis * 144 + 72, bytes((8, 2, v["range_turns"]))),
        (WEAPON + 8, bytes((1, 0, 0))), (ROAD_RATE, word(3)),
        (layout.SOCIAL_MORALE + layout.FACTION_STRIDE, word(0)),
        (layout.FACTION_RULE_MORALE + layout.FACTION_RULE_STRIDE, word(0)),
        (layout.FACTION_RULE_FLAGS + layout.FACTION_RULE_STRIDE, bytes(8)), (MARITIME, word(-1)),
        (HUMAN_MASK, word(1 << 2)),  # faction 1 is AI-controlled for the arrival block
        (table_entry, oracle.image[table_entry - IMAGE_BASE:table_entry - IMAGE_BASE + 4]),
    ]
    writable = [(STACK_BASE, STACK_BASE + len(stack)), (actor + 4, actor + 8),
                (actor + 16, actor + 17), (actor + 37, actor + 38)]
    turn_code = (TURN_AIR, TURN_INCREMENT, SPEED, PROTOTYPE_SPEED, ABILITY, MORALE, STACK_CHECK, RANGE)
    results = {}
    for key, code, start, stops, registers in (
        ("turn_upkeep", turn_code, TURN_AIR[1], TURN_STOPS, {"esp": frame}),
        ("order_arrival", (ORDER_AIR, ORDER_SITE, ORDER_CONTINUE, ABILITY), ORDER_AIR[1], ORDER_STOPS,
         {"esp": frame, "edi": 52, "esi": 1}),
    ):
        machine = Blocks(oracle.image, [f[1:] for f in code], fixture, writable)
        pc = run_until_first(machine, start, stops, registers)
        results[key] = {"checkpoint": stops[pc], "damage": machine.read(actor + 16, 1)[0],
                        "movement_turns": machine.read(actor + 37, 1)[0],
                        "state_flags": machine.i32(actor + 4)}
    return results


def observe(oracle, v):
    query = v["query"]
    if query == "fuel":
        return observe_fuel(oracle, v)
    if query == "speed":
        return observe_speed(oracle, v)
    if query == "transport":
        chassis = v["chassis"]
        fixture = [(CHASSIS + 144 * chassis + 73, bytes((TRIADS[chassis], 0, v["chassis_cargo"])))]
        value = oracle.execute(ALGORITHM, (chassis, ability_mask(v), v["reactor"]), fixture, function=TRANSPORT)
        return {"design_capacity": value}
    if query == "cargo":
        design = DESIGNS + 52 * v["design"]
        fixture = [(VEHICLE + 10, struct.pack("<h", v["design"])), (VEHICLE + 36, bytes([v["morale"]])),
                   (design + 37, bytes([0])), (design + 40, bytes([v["stored_capacity"]])),
                   (WEAPON + 8, struct.pack("<b", -1 if v["psi_offense"] else 1))]
        return {"vehicle_capacity": oracle.execute(ALGORITHM, (0,), fixture, function=CARGO)}
    tech = v["orbital_tech"]
    fixture = [(0x9BA4B8, word(tech)), (0x9BA430, word(v["ordinary_range"])),
               (layout.MAP_DIMENSIONS, struct.pack("<ii", v["width"], v["height"]))]
    if tech >= 0:
        fixture.extend([(TECH_TABLE + TECH_STRIDE * tech + 36, struct.pack("<ii", -1, -1)),
                        (TECH_OWNERS + tech, bytes([v["tech_owners"]]))])
    fixture.extend(project(0x95A088, 3, v["elevator_owner"]))
    return {"drop_range": oracle.execute(ALGORITHM, (v["faction"],), fixture, function=DROP_RANGE,
                                         dependencies=(HAS_TECH[1:],))}
