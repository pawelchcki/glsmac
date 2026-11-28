"""Original coastal Transport cargo and disembarkation for one Scout."""

from dataclasses import dataclass

from protocol import ProtocolError
from ui import workshop_naval_launch_contract as launch
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_transport_cargo.v1"
PRODUCTION_CASE = "workshop-coastal-transport-production-east-launch"
SCOUT = {"runtime_id": 0, "owner": 1, "x": 19, "y": 67, "prototype_id": 2, "prototype_name": "Scout Patrol",
         "damage": 0, "order_code": 0, "movement_spent": 0, "work": 0, "home_base_id": -1}
BOARD_LABEL = "SENTRY/BOARD TRANSPORT"
UNLOAD_LABEL = "UNLOAD TRANSPORT"


@dataclass(frozen=True)
class Point:
    action: str
    control: str | tuple[int, int] | None
    selection: int
    scout_x: int
    scout_order: int
    scout_spent: int
    ship_x: int
    boarding_word: int
    cargo: int | None
    menu: str


STEPS = (
    Point("docked", None, 7, 19, 2, 0, 19, -1, 0, "closed"),
    Point("pick-scout", (305, 724), 0, 19, 0, 0, 19, -1, None, "closed"),
    Point("open-board-menu", (60, 539), 0, 19, 0, 0, 19, -1, None, "main"),
    Point("open-board-action", (27, 427), 0, 19, 0, 0, 19, -1, None, "action"),
    Point("board-scout", BOARD_LABEL, 7, 19, 1, 0, 19, 7, 1, "main"),
    Point("launch-loaded", "KP_Right", 7, 21, 1, 0, 21, 7, 1, "closed"),
    Point("open-unload-menu", (60, 539), 7, 21, 1, 0, 21, 7, 1, "main"),
    Point("open-unload-action", (27, 427), 7, 21, 1, 0, 21, 7, 1, "action"),
    Point("activate-unload", UNLOAD_LABEL, 0, 21, 0, 0, 21, 7, None, "main"),
    Point("disembark", "KP_Left", 7, 19, 0, 3, 21, 7, 0, "closed"),
)


def validate_case(case):
    expected = {"production_case": PRODUCTION_CASE, "start_checkpoint": "complete-production",
                "actions": [step.action for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Transport cargo case or controls")


def actors(step):
    scout = dict(SCOUT, x=step.scout_x, order_code=step.scout_order, movement_spent=step.scout_spent)
    ship = launch.BIRTH if step.ship_x == 19 else launch.LAUNCHED
    return scout, ship


def validate_point(point, step):
    action, world = step.action, point["world"]
    if (point["action"], world["turn"], point["modal_state"], point["map_selection"], point["workshop_open"]) != (
        action, 2, int(step.menu == "action"), {"mode": 1, "unit_runtime_id": step.selection}, False,
    ):
        raise ProtocolError(f"Original Transport cargo year, selection, or mode differs at {action}")
    if tuple(row for row in world["units"] if row["owner"] == 1) != actors(step):
        raise ProtocolError(f"Original Transport cargo unit identities, orders, or movement differ at {action}")
    if point["scout_boarding_word"] != step.boarding_word:
        raise ProtocolError("Original cargo Scout boarding word differs")
    human = [(row["id"], row["owned_tech_ids"]) for row in world["players"] if row["is_human"]]
    if human != [(1, launch.TECHNOLOGIES)] or [row["id"] for row in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Transport cargo lost a faction or the declared technology fixture")
    city = point["human_base"]
    if (point["base_name"], point["queue_size"], city["runtime_id"], city["owner"], city["x"], city["y"],
            city["project_id"], city["raw_minerals"], point["design"]) != (
        "Gaia's Landing", 0, 0, 1, 19, 67, 68, 0, launch.SHIP,
    ):
        raise ProtocolError("Original Transport cargo base or authored design differs")
    dock = [identity for identity, x in ((0, step.scout_x), (7, step.ship_x)) if x == 19]
    land, shore = point["tile_anchors"]
    if (point["garrison"], land["xy"], land["contour"], land["region"], land["base_present"], land["vehicle_present"],
            shore["xy"], shore["contour"], shore["region"], shore["base_present"], shore["vehicle_present"]) != (
        dock, [19, 67], 64, 1, True, bool(dock), [21, 67], 50, 65, False, step.ship_x == 21,
    ):
        raise ProtocolError("Original Transport cargo city or water occupants differ")
    records = elements_by_id(point)
    scout = step.selection == 0
    x = step.scout_x if scout else step.ship_x
    expected = {"selected-unit": "SCOUT PATROL" if scout else "TRANSPORT",
                "unit-stats": "(1-1-1)" if scout else "(0-2-3)",
                "support": "INDEPENDENT" if scout else "GAIA'S LANDING",
                "moves": "MOVES: 1" if scout else "MOVES: 3" if x == 19 else "MOVES: 2",
                "tile-coordinates": f"({x},67)", "tile-terrain": "FLAT & ARID" if x == 19 else "OCEAN SHELF",
                "tile-height": "ELEV: 236M" if x == 19 else "DEPTH: 488M",
                "city-label": "GAIA'S LANDING", "year": "MISSION YEAR 2102", "orders": "NO ORDERS"}
    if any(records[key]["label"] != label for key, label in expected.items()):
        raise ProtocolError(f"Original Transport cargo painted HUD differs at {action}")
    if (records.get("cargo") or {}).get("label") != (None if scout else f"CARGO: {step.cargo}/2"):
        raise ProtocolError(f"Original Transport cargo shown count differs at {action}")
    if ("main-menu" in records) != (step.menu != "closed"):
        raise ProtocolError("Original Transport cargo main menu visibility differs")
    if ("action-menu" in records) != (step.menu == "action"):
        raise ProtocolError("Original Transport cargo Action menu visibility differs")
    if step.menu != "closed" and records["action-header"]["selected"] != (step.menu == "action"):
        raise ProtocolError("Original Transport cargo Action header focus differs")
    if step.menu == "action":
        enabled = [r["label"] for r in records.values() if r["id"].startswith("command-") and r["role"] == "option"
                   and r["tone"] == "light"]
        if enabled != ([BOARD_LABEL] if scout else [UNLOAD_LABEL, BOARD_LABEL]):
            raise ProtocolError("Original Transport cargo visible commands differ")
        if records["command-board-shortcut"]["label"] != "L" or (
            not scout and records["command-unload-shortcut"]["label"] != "SHIFT+U"
        ):
            raise ProtocolError("Original Transport cargo command shortcut paint differs")


def validate_output(output):
    if output["coast"] != launch.COAST:
        raise ProtocolError("Original Transport cargo coast differs")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original Transport cargo trace is incomplete")
    starting_world = trace[0]["world"]
    for point, step in zip(trace, STEPS, strict=True):
        validate_point(point, step)
        own = {row["runtime_id"]: row for row in actors(step)}
        expected = dict(starting_world, units=[own.get(row["runtime_id"], row) for row in starting_world["units"]])
        if point["world"] != expected:
            raise ProtocolError("Original Transport cargo controls changed other observed world fields")
