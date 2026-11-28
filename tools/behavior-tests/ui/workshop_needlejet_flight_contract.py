"""Original Needlejet production, first-air milestone, and first out-and-back flight."""

from copy import deepcopy

from protocol import ProtocolError
from ui.workshop_component_locations_contract import DRAFT
from ui.workshop_needlejet_contract import AIR_SUPERIORITY, DESIGN, FIXTURE as AIR_FIXTURE, HIGH_MORALE, TECHNOLOGIES
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_needlejet_flight.v1"
MINERALS = {"natural": 9, "staged": 23, "project_id": 65}
FIXTURE = {**AIR_FIXTURE, "confirmed_project_mineral_input": MINERALS, "year_limit": 2102}
STEPS = (
    ("initial", None, "map", 1, 0),
    ("open-workshop", "u", "workshop", 1, 1),
    ("open-ability", (727, 309), "ability", 1, 2),
    ("highlight-air-superiority", "Down", "ability", 1, 2),
    ("highlight-high-morale", "Down", "ability", 1, 2),
    ("choose-high-morale", "Return", "workshop", 1, 1),
    ("apply-design", (295, 500), "workshop", 1, 1),
    ("leave-workshop", (295, 524), "map", 1, 0),
    ("open-base", "Return", "base", 1, 0),
    ("open-production-picker", (187, 724), "production-picker", 1, 1),
    ("highlight-needlejet", (376, 116), "production-picker", 1, 1),
    ("confirm-production", (562, 516), "base", 1, 0),
    ("close-base", "Escape", "map", 1, 0),
    ("hold-scout", "hold", "map", 1, 0),
    ("stage-minerals", "stage", "map", 1, 0),
    ("complete-production", "next-turn", "milestone", 2, 1),
    ("back-to-gallery", (925, 759), "gallery", 2, 1),
    ("close-gallery", (925, 759), "map", 2, 0),
    ("fly-east", "KP_Right", "map", 2, 0),
    ("return-west", "KP_Left", "map", 2, 0),
)
BIRTH = {"runtime_id": 7, "owner": 1, "x": 19, "y": 67, "prototype_id": 65,
         "prototype_name": "Trained Gun Needlejet", "damage": 0, "order_code": 0,
         "movement_spent": 0, "work": 0, "home_base_id": 0}
EAST = {**BIRTH, "x": 21, "movement_spent": 3}
RETURNED = {**BIRTH, "movement_spent": 6}
AIR_STATES = {"close-gallery": (BIRTH, "20/20", 10), "fly-east": (EAST, "19/20", 9),
              "return-west": (RETURNED, "18/20", 8)}
BUILD_NOTICE = "GAIA'S LANDING BUILDS TRAINED GUN NEEDLEJET."
LAST_DRAFT_STEPS = {"choose-high-morale", "apply-design"}


def validate_case(case):
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": FIXTURE, "actions": [s[0] for s in STEPS[1:]]}:
        raise ProtocolError("Unsupported original Needlejet flight fixture or controls")


def validate_point(point, step):
    action, _, screen, turn, modal = step
    world = point["world"]
    if (point["action"], point["render"]["screen"], world["turn"], point["modal_state"]) != (action, screen, turn, modal):
        raise ProtocolError(f"Original Needlejet flight checkpoint differs at {action}")
    human = [row for row in world["players"] if row["is_human"]]
    if ([p["id"] for p in world["players"]] != list(range(1, 8))
            or [(p["id"], p["owned_tech_ids"]) for p in human] != [(1, TECHNOLOGIES)]):
        raise ProtocolError("Original Needlejet flight lost a faction or verified starting technology")
    order = [row[0] for row in STEPS]
    index = order.index(action)
    if point["design"] != (DESIGN if index >= order.index("apply-design") else None):
        raise ProtocolError("Original Needlejet flight active design differs")
    opened = screen in ("workshop", "ability")
    draft = {**DRAFT, "slot": 65, "chassis_id": 5,
             "ability_flags": HIGH_MORALE if action in LAST_DRAFT_STEPS else AIR_SUPERIORITY} if opened else None
    if point["draft"] != draft or point["workshop_open"] != opened:
        raise ProtocolError("Original Needlejet flight design draft or Workshop visibility differs")
    project = 65 if index >= order.index("confirm-production") else 1
    minerals = 0 if turn == 2 else MINERALS["staged"] if action == "stage-minerals" else MINERALS["natural"]
    city = point["human_base"]
    if (city["runtime_id"], city["owner"], city["x"], city["y"], city["project_id"], city["raw_minerals"],
            point["queue_size"]) != (0, 1, 19, 67, project, minerals, 0):
        raise ProtocolError("Original Needlejet flight base or project stock differs")
    actor = AIR_STATES[action][0] if action in AIR_STATES else BIRTH
    if [row for row in world["units"] if row["prototype_id"] == DESIGN["slot"]] != ([actor] if turn == 2 else []):
        raise ProtocolError("Original Needlejet flight birth or travel differs")
    if point["garrison"] != ([0, 7] if turn == 2 and action != "fly-east" else [0]):
        raise ProtocolError("Original Needlejet flight garrison differs")
    land, east = point["tile_anchors"]
    if (land["xy"], land["base_present"], land["vehicle_present"], east["xy"], east["base_present"],
            east["vehicle_present"]) != ([19, 67], True, True, [21, 67], False, action == "fly-east"):
        raise ProtocolError("Original Needlejet flight tile occupants differ")
    records = elements_by_id(point)
    if screen == "production-picker":
        selected = 1 if action == "highlight-needlejet" else 4
        if (point["picker"]["selected_index"], point["picker"]["items"][1]["native_id"],
                records["design-turns"]["label"], records["design-stats"]["label"]) != (selected, 65, "15 TURNS", "1-1-10"):
            raise ProtocolError("Original Needlejet flight picker selection or details differ")
    elif point["picker"] is not None:
        raise ProtocolError("Original Needlejet flight picker leaked outside its modal")
    if action == "apply-design" and point["render"]["cost_minerals"] != 24:
        raise ProtocolError("Original Needlejet flight Workshop quote differs")
    if action == "confirm-production" and point["render"]["turn_estimate"] != "TURNS: 15":
        raise ProtocolError("Original Needlejet flight natural turn estimate differs")
    if screen in ("milestone", "gallery"):
        if records["action-label"]["label"] != ("BACK" if screen == "milestone" else "CLOSE"):
            raise ProtocolError("Original first-air milestone screen differs")
    if action in AIR_STATES:
        _, fuel, moves = AIR_STATES[action]
        expected = ("TRAINED GUN NEEDLEJET", "(1-1-10, TRAINED)", "GAIA'S LANDING", f"MOVES: {moves}",
                    "FUEL:", fuel, f"({actor['x']},67)", "NO ORDERS")
        ids = ("unit-name", "stats", "home-base", "moves", "fuel-caption", "visible-fuel", "tile-coordinates", "orders")
        if tuple(records[key]["label"] for key in ids) != expected:
            raise ProtocolError("Original Needlejet flight HUD fuel, movement, or identity differs")
        if point["map_selection"] != {"mode": 1, "unit_runtime_id": 7}:
            raise ProtocolError("Original Trained Gun Needlejet is no longer selected")
        if action == "close-gallery" and records["production-notice"]["label"] != BUILD_NOTICE:
            raise ProtocolError("Original Needlejet production notice differs")


def validate_output(output):
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original Needlejet flight trace is incomplete")
    for point, step in zip(trace, STEPS, strict=True):
        validate_point(point, step)
    points = {point["action"]: point for point in trace}
    expected = deepcopy(points["hold-scout"]["world"])
    city, = [row for row in expected["bases"] if row["owner"] == 1]
    city["raw_minerals"] = MINERALS["staged"]
    if points["stage-minerals"]["world"] != expected:
        raise ProtocolError("Original aircraft mineral input changes additional observed world fields")
    for action, aircraft in (("fly-east", EAST), ("return-west", RETURNED)):
        expected = deepcopy(points["close-gallery"]["world"])
        index, = [i for i, row in enumerate(expected["units"]) if row["runtime_id"] == BIRTH["runtime_id"]]
        expected["units"][index] = aircraft
        if points[action]["world"] != expected:
            raise ProtocolError("Original Needlejet flight changed other observed world fields")
