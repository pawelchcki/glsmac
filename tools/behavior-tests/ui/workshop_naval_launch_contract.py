"""Original coastal Transport production and initial eastward launch."""

from copy import deepcopy

from protocol import ProtocolError
from ui.workshop_coastal_foil_contract import COAST, FIXTURE as COAST_FIXTURE, SHIP, TECHNOLOGIES
from ui.workshop_component_locations_contract import DRAFT
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_naval_launch.v1"
MINERALS = {"natural": 9, "staged": 31, "project_id": 68}
FIXTURE = {**COAST_FIXTURE, "confirmed_project_mineral_input": MINERALS, "year_limit": 2102}
STEPS = (
    ("initial", None, "map", 1, 0),
    ("open-workshop", "u", "workshop", 1, 1),
    ("open-weapon", (295, 305), "weapon", 1, 2),
    ("choose-transport", (724, 501), "workshop", 1, 1),
    ("open-armor", (295, 401), "armor", 1, 2),
    ("choose-synthmetal", (402, 219), "workshop", 1, 1),
    ("apply-design", (295, 500), "workshop", 1, 1),
    ("leave-workshop", (295, 524), "map", 1, 0),
    ("open-base", "Return", "base", 1, 0),
    ("open-production-picker", (187, 724), "production-picker", 1, 1),
    ("highlight-transport", (645, 116), "production-picker", 1, 1),
    ("confirm-production", (562, 516), "base", 1, 0),
    ("close-base", "Escape", "map", 1, 0),
    ("hold-scout", "hold", "map", 1, 0),
    ("stage-minerals", "stage", "map", 1, 0),
    ("complete-production", "next-turn", "map", 2, 0),
    ("launch-east", "KP_Right", "map", 2, 0),
)
BIRTH = {"runtime_id": 7, "owner": 1, "x": 19, "y": 67, "prototype_id": 68, "prototype_name": "Transport",
         "damage": 0, "order_code": 0, "movement_spent": 0, "work": 0, "home_base_id": 0}
LAUNCHED = {**BIRTH, "x": 21, "movement_spent": 3}
BUILD_NOTICE = "GAIA'S LANDING BUILDS TRANSPORT."
BEFORE_BUILD = {"slot": 68, "chassis_id": 3}
DRAFTS = {
    "open-workshop": (17, 0), "open-weapon": (17, 0), "choose-transport": (19, 0),
    "open-armor": (19, 0), "choose-synthmetal": (19, 1), "apply-design": (19, 1),
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": FIXTURE, "actions": [s[0] for s in STEPS[1:]]}:
        raise ProtocolError("Unsupported original naval launch fixture or controls")


def validate_point(point, step):
    action, _, screen, turn, modal = step
    world = point["world"]
    if (point["action"], point["render"]["screen"], world["turn"], point["modal_state"]) != (action, screen, turn, modal):
        raise ProtocolError("Original naval launch checkpoint differs")
    human = [row for row in world["players"] if row["is_human"]]
    if ([row["id"] for row in world["players"]] != list(range(1, 8))
            or [(row["id"], row["owned_tech_ids"]) for row in human] != [(1, TECHNOLOGIES)]):
        raise ProtocolError("Original naval launch lost a faction or its starting technology")
    names = [row[0] for row in STEPS]
    index = names.index(action)
    if point["design"] != (SHIP if index >= names.index("apply-design") else None):
        raise ProtocolError("Original naval launch active design differs")
    draft = None
    if action in DRAFTS:
        weapon, armor = DRAFTS[action]
        draft = {**DRAFT, **BEFORE_BUILD, "weapon_id": weapon, "armor_id": armor}
    if point["draft"] != draft or point["workshop_open"] != bool(draft):
        raise ProtocolError("Original naval launch draft or Workshop visibility differs")
    project = 68 if index >= names.index("confirm-production") else 1
    stock = 0 if turn == 2 else MINERALS["staged"] if action == "stage-minerals" else MINERALS["natural"]
    city = point["human_base"]
    if (point["base_name"], point["queue_size"], city["runtime_id"], city["owner"], city["x"], city["y"],
            city["project_id"], city["raw_minerals"]) != ("Gaia's Landing", 0, 0, 1, 19, 67, project, stock):
        raise ProtocolError("Original naval launch base, project, or mineral stock differs")
    launch = action == "launch-east"
    actors = [row for row in world["units"] if row["prototype_id"] == SHIP["slot"]]
    if actors != ([LAUNCHED if launch else BIRTH] if turn == 2 else []):
        raise ProtocolError("Original Transport identity, home, movement or tile differs")
    if point["garrison"] != ([0, 7] if action == "complete-production" else [0]):
        raise ProtocolError("Original naval launch garrison differs")
    land, water = point["tile_anchors"]
    occupied = water["vehicle_present"] and water["occupant_slot"] == 1
    if (land["xy"], land["contour"], land["region"], land["base_present"], land["vehicle_present"],
        water["xy"], water["contour"], water["region"], water["base_present"], occupied) != (
        [19, 67], 64, 1, True, True, [21, 67], 50, 65, False, launch,
    ):
        raise ProtocolError("Original naval launch coastal tile anchors differ")
    records = elements_by_id(point)
    if screen == "production-picker":
        state = point["picker"]
        selected = 3 if action == "highlight-transport" else 7
        if state["selected_index"] != selected or state["items"][3]["native_id"] != SHIP["slot"] or (
            records["transport-label"]["label"], records["transport-turns"]["label"], records["transport-stats"]["label"]
        ) != ("TRANSPORT", "23 TURNS", "0-2-3"):
            raise ProtocolError("Original naval launch picker selection differs")
    elif point["picker"] is not None:
        raise ProtocolError("Original naval launch has picker results outside its modal")
    if action == "confirm-production" and point["render"]["turn_estimate"] != "TURNS: 23":
        raise ProtocolError("Original naval launch production estimate differs")
    if action == "apply-design" and point["render"]["cost_minerals"] != 32:
        raise ProtocolError("Original naval launch Workshop price differs")
    if turn == 2:
        if point["map_selection"] != {"mode": 1, "unit_runtime_id": 7}:
            raise ProtocolError("Original Transport is not the active map unit")
        fields = ("selected-unit", "unit-stats", "home-base", "tile-coordinates", "moves", "cargo", "world-city-name")
        expected = ("TRANSPORT", "(0-2-3)", "GAIA'S LANDING", "(21,67)" if launch else "(19,67)",
                    "MOVES: 2" if launch else "MOVES: 3", "CARGO: 0/2", "GAIA'S LANDING")
        if tuple(records[key]["label"] for key in fields) != expected:
            raise ProtocolError("Original naval launch displayed unit or map anchor differs")
        if launch and (records["water-kind"]["label"], records["water-depth"]["label"]) != ("OCEAN SHELF", "DEPTH: 488M"):
            raise ProtocolError("Original launched Transport did not show its shallow-water terrain")
        if not launch and records["production-notice"]["label"] != BUILD_NOTICE:
            raise ProtocolError("Original naval production notice differs")


def validate_output(output):
    if output["coast"] != COAST:
        raise ProtocolError("Original naval launch did not start on the declared coast")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original naval launch trace is incomplete")
    for point, step in zip(trace, STEPS, strict=True):
        validate_point(point, step)
    points = {point["action"]: point for point in trace}
    original_units = {row["runtime_id"]: (row["owner"], row["prototype_id"]) for row in points["initial"]["world"]["units"]}
    for point in trace:
        actors = {row["runtime_id"]: (row["owner"], row["prototype_id"]) for row in point["world"]["units"]}
        if any(actors.get(index) != identity for index, identity in original_units.items()):
            raise ProtocolError("Original naval launch lost a starting unit identity")
    expected = deepcopy(points["hold-scout"]["world"])
    city, = [row for row in expected["bases"] if row["owner"] == 1]
    city["raw_minerals"] = MINERALS["staged"]
    if points["stage-minerals"]["world"] != expected:
        raise ProtocolError("Original naval launch mineral fixture changed additional fields")
    expected = deepcopy(points["complete-production"]["world"])
    index, = [i for i, row in enumerate(expected["units"]) if row["runtime_id"] == BIRTH["runtime_id"]]
    expected["units"][index] = LAUNCHED
    if points["launch-east"]["world"] != expected:
        raise ProtocolError("Original naval launch movement changed additional observed world fields")
