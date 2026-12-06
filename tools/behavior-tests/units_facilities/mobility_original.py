"""Measure movement allowances, cargo capacity, flight turns and orbital drop range in SMAX."""

import struct

from combat.trace_runner import run_adapter
from economy.blocks import Blocks
from original import FACTION_STRIDE, IMAGE_BASE, MAP_WIDTH, STACK_BASE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from protocol import ProtocolError, _fields
from units_facilities.checkpoints import run_until_first


ALGORITHM = "unit.mobility_capacity_range.v1"
PROTOTYPE_SPEED = ("speed_proto", 0x005C13B0, 0x005C1532)
SPEED = ("speed", 0x005C1540, 0x005C1752)
TRANSPORT = ("transport_val", 0x0057D510, 0x0057D556)
CARGO = ("veh_cargo", 0x005C1760, 0x005C17C4)
DROP_RANGE = ("drop_range", 0x00500320, 0x0050037C)
ABILITY = ("has_abil", 0x005BF1F0, 0x005BF310)
MORALE = ("morale_veh", 0x005C0E40, 0x005C1143)
HAS_TECH = ("has_tech", 0x005B9F20, 0x005B9F89)
TURN_AIR = ("turn_upkeep first aircraft", 0x005258C0, 0x00525ABD)
TURN_INCREMENT = ("turn_upkeep flight-turn increment", 0x00525B3B, 0x00525B4F)
ORDER_AIR = ("order_veh arrival fuel decision", 0x00598DB1, 0x00599159)
STACK_CHECK = ("stack_check (carrier ability)", 0x005B9580, 0x005B9BB8)
RANGE = ("range", 0x00422F00, 0x00422F1E)
FUNCTIONS = (PROTOTYPE_SPEED, SPEED, TRANSPORT, CARGO, DROP_RANGE, ABILITY, MORALE, HAS_TECH,
             TURN_AIR, TURN_INCREMENT, ORDER_AIR, STACK_CHECK, RANGE)
FUEL_SITES = ("open", "base", "airbase", "carrier", "escort")
TURN_STOPS = {0x00525ABC: "next_vehicle", 0x00525B4B: "incremented_before_return",
              0x00525AB4: "before_vehicle_destruction"}
ORDER_STOPS = {0x0059912C: "refuelled_before_skip", 0x0059902F: "before_home_order",
               0x00599154: "continue_order"}

ABILITIES = {
    "air_superiority": 0x20, "antigrav": 0x400, "heavy_transport": 0x80000,
    "slow": 0x800000, "fuel_nanocells": 0x8000000,
}
TRIADS = (0, 0, 0, 1, 1, 2, 2, 2, 2)
VEHICLE = 0x00952828
DESIGNS = 0x009AB868
CHASSIS = 0x0094A330
WEAPON = 0x0094AE60  # single synthetic weapon in slot zero
ROAD_RATE = 0x00949738
BASE_OWNER = 0x0097D044
BOUNDS = {
    "fuel": {"chassis": (5, 8), "range_turns": (0, 255), "movement_turns": (0, 255),
             "moves_spent": (0, 255), "reactor": (1, 4), "damage": (0, 39)},
    "speed": {"design": (0, 511), "faction": (1, 7), "chassis": (0, 8),
              "chassis_speed": (1, 127), "reactor": (1, 4), "damage": (0, 255),
              "morale": (0, 6), "road_rate": (1, 12)},
    "transport": {"chassis": (0, 8), "chassis_cargo": (0, 255), "reactor": (1, 4)},
    "cargo": {"design": (0, 511), "stored_capacity": (0, 255), "morale": (0, 6)},
    "drop": {"faction": (1, 7), "width": (4, 512), "height": (2, 512),
             "ordinary_range": (1, 500), "orbital_tech": (-2, 88), "tech_owners": (0, 255)},
}
EXTRA_FIELDS = {
    "fuel": ("site",),
    "speed": ("abilities", "transport_mode", "psi_offense", "cloudbase_owner", "maritime_owner"),
    "transport": ("abilities",), "cargo": ("psi_offense",), "drop": ("elevator_owner",),
}


def validate_case(case):
    values = case["input"]
    query = values.get("query") if isinstance(values, dict) else None
    if case["algorithm"] != ALGORITHM or type(query) is not str or query not in BOUNDS:
        raise ProtocolError("unknown mobility query")
    _fields(values, ["query", *BOUNDS[query], *EXTRA_FIELDS[query]])
    for name, (low, high) in BOUNDS[query].items():
        value = values[name]
        if type(value) is not int or not low <= value <= high:
            raise ProtocolError(f"{name} must be an integer in {low}..{high}")
    for name in EXTRA_FIELDS[query]:
        value = values[name]
        if name == "site":
            if value not in FUEL_SITES:
                raise ProtocolError("unknown aircraft site")
        elif name == "abilities":
            allowed = ABILITIES if query == "speed" else ("heavy_transport", "slow")
            if (not isinstance(value, list) or any(type(a) is not str or a not in allowed for a in value)
                    or value != sorted(set(value))):
                raise ProtocolError("abilities must be unique, sorted supported names")
        elif name.endswith("_owner"):
            if value is not None and (type(value) is not int or not 1 <= value <= 7):
                raise ProtocolError(f"{name} must be null or a player faction")
        elif type(value) is not bool:
            raise ProtocolError(f"{name} must be boolean")
    if query == "fuel" and values["damage"] >= 10 * values["reactor"]:
        raise ProtocolError("aircraft must start alive")
    if query == "drop" and values["width"] % 2:
        raise ProtocolError("width must be even")
    return values


def word(value):
    return struct.pack("<i", value)


def project(address, host, owner):
    return [(address, word(-1))] if owner is None else [
        (address, word(host)), (BASE_OWNER + 308 * host, bytes([owner])),
    ]


def ability_mask(values):
    return sum(ABILITIES[name] for name in values["abilities"])


def observe_speed(oracle, v):
    design = DESIGNS + 52 * v["design"]
    faction = v["faction"]
    design_faction = v["design"] // 64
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
        (ROAD_RATE, word(v["road_rate"])), (0x0096CC68 + faction * FACTION_STRIDE, word(0)),
        (0x00946F28 + faction * 1436, word(0)),  # faction morale modifier
    ]
    for slot in sorted({faction, design_faction}):
        fixture.append((0x00946F58 + slot * 1436, struct.pack("<ii", 0, 0)))  # rule flags / bonus count
    fixture.extend(project(0x009A65A0, 1, v["cloudbase_owner"]))
    fixture.extend(project(0x009A653C, 2, v["maritime_owner"]))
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

    frame = STACK_BASE + 0x900
    stack = bytearray(0x1000)
    # order_veh's active vehicle id, owner mask, and destination (2, 0).
    for offset, value in ((8, 1), (-0x38, 2), (-0x14, 2), (-0x10, 0)):
        struct.pack_into("<i", stack, frame - STACK_BASE + offset, value)
    # Map only the entry in the verified PE's original stack_check jump table
    # that the caller requests. No dispatch destination is supplied by Python.
    table_entry = 0x005B9BB8 + 4 * 6
    design = DESIGNS + 64 * 52
    ship = DESIGNS + 65 * 52
    fixture = [
        (STACK_BASE, stack), (VEHICLE, vehicles), (0x009A64C8, word(2)),
        (0x0068FAF0, word(2)), (0x0094A30C, word(tiles_addr)), (tiles_addr, tiles),
        (design + 32, word(0)), (design + 36, bytes((chassis, 0, 0, v["reactor"]))),
        (design + 42, bytes(1)), (ship + 32, word(0x80 if v["site"] == "carrier" else 0)),
        (ship + 36, bytes((4, 0, 0, 1))),
        (CHASSIS + chassis * 144 + 72, bytes((8, 2, v["range_turns"]))),
        (WEAPON + 8, bytes((1, 0, 0))), (ROAD_RATE, word(3)),
        (0x0096CC68 + FACTION_STRIDE, word(0)), (0x00946F28 + 1436, word(0)),
        (0x00946F58 + 1436, bytes(8)), (0x009A65A0, word(-1)), (0x009A653C, word(-1)),
        (0x009A64E8, word(1 << 2)),  # faction 1 is AI-controlled for the arrival block
        (table_entry, oracle.image[table_entry-IMAGE_BASE:table_entry-IMAGE_BASE+4]),
    ]
    writable = [(STACK_BASE, STACK_BASE + len(stack)), (actor + 4, actor + 8),
                (actor + 16, actor + 17), (actor + 37, actor + 38)]
    turn_code = (TURN_AIR, TURN_INCREMENT, SPEED, PROTOTYPE_SPEED, ABILITY, MORALE, STACK_CHECK, RANGE)
    results = {}
    for key, code, start, stops, registers in (
        ("turn_upkeep", turn_code, TURN_AIR[1], TURN_STOPS, {"esp": frame}),
        ("order_arrival", (ORDER_AIR, ABILITY), ORDER_AIR[1], ORDER_STOPS,
         {"esp": frame - 0x100, "ebp": frame, "edi": 52, "esi": 1}),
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
    fixture = [(0x009497C8, word(tech)), (0x00949740, word(v["ordinary_range"])),
               (MAP_WIDTH, struct.pack("<ii", v["width"], v["height"]))]
    if tech >= 0:
        fixture.extend([(TECH_TABLE + TECH_STRIDE * tech + 36, struct.pack("<ii", -1, -1)),
                        (TECH_OWNERS + tech, bytes([v["tech_owners"]]))])
    fixture.extend(project(0x009A6580, 3, v["elevator_owner"]))
    return {"drop_range": oracle.execute(ALGORITHM, (v["faction"],), fixture, function=DROP_RANGE,
                                         dependencies=(HAS_TECH[1:],))}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
