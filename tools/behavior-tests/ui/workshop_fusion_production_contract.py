"""Original Fusion design authoring, production, and first completed unit."""

from copy import deepcopy

from protocol import ProtocolError
from ui.workshop_component_locations_contract import DRAFT
from ui.workshop_fusion_contract import DESIGN, FIXTURE as REACTOR_FIXTURE, TECHNOLOGIES
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_fusion_production.v1"
MINERALS = {"natural": 9, "staged": 23, "project_id": 64}
FIXTURE = {**REACTOR_FIXTURE, "confirmed_project_mineral_input": MINERALS, "year_limit": 2102}
STEPS = (
    ("initial", None, "map", 1, 0),
    ("open-workshop", "u", "workshop", 1, 1),
    ("open-reactor", (725, 215), "reactor-picker", 1, 2),
    ("choose-fission", (295, 219), "workshop", 1, 1),
    ("reopen-reactor", (725, 215), "reactor-picker", 1, 2),
    ("choose-fusion", (400, 219), "workshop", 1, 1),
    ("apply-design", (295, 500), "workshop", 1, 1),
    ("leave-workshop", (295, 524), "map", 1, 0),
    ("open-base", "Return", "base", 1, 0),
    ("open-production-picker", (187, 724), "production-picker", 1, 1),
    ("highlight-design", (241, 116), "production-picker", 1, 1),
    ("confirm-production", (562, 516), "base", 1, 0),
    ("close-base", "Escape", "map", 1, 0),
    ("hold-scout", "hold", "map", 1, 0),
    ("stage-minerals", "stage", "map", 1, 0),
    ("complete-production", "next-turn", "map", 2, 0),
)
BIRTH = {"runtime_id": 7, "owner": 1, "x": 19, "y": 67, "prototype_id": 64,
         "prototype_name": "Scout Infantry", "damage": 0, "order_code": 0,
         "movement_spent": 0, "work": 0, "home_base_id": 0}
BUILD_NOTICE = "GAIA'S LANDING BUILDS SCOUT INFANTRY."


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [step[0] for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Fusion production fixture or controls")


def validate_point(point, step):
    action, _, screen, turn, modal = step
    world = point["world"]
    if (point["action"], point["render"]["screen"], world["turn"], point["modal_state"]) != (action, screen, turn, modal):
        raise ProtocolError(f"Original Fusion production checkpoint differs at {action}")
    if ([row["id"] for row in world["players"]] != list(range(1, 8))
            or sorted(row["owner"] for row in world["bases"]) != list(range(1, 8))):
        raise ProtocolError("Original Fusion production requires all seven factions")
    human = [row for row in world["players"] if row["is_human"]]
    if [(row["id"], row["owned_tech_ids"]) for row in human] != [(1, TECHNOLOGIES)]:
        raise ProtocolError("Original Fusion production source fixture did not grant Fusion Power")
    human_base = point["human_base"]
    if human_base not in world["bases"] or (human_base["owner"], human_base["runtime_id"]) != (1, BIRTH["home_base_id"]):
        raise ProtocolError("Original Fusion production has no matching home base")
    names = [row[0] for row in STEPS]
    index = names.index(action)
    if point["design"] != (DESIGN if index >= names.index("apply-design") else None):
        raise ProtocolError(f"Original Fusion production design differs at {action}")
    stock = {"stage-minerals": MINERALS["staged"], "complete-production": 0}.get(action, MINERALS["natural"])
    project = MINERALS["project_id"] if index >= names.index("confirm-production") else 1
    if (human_base["project_id"], human_base["raw_minerals"]) != (project, stock):
        raise ProtocolError(f"Original Fusion production project or stock differs at {action}")
    on_design = screen in ("workshop", "reactor-picker")
    expected_reactor = 1 if action in ("choose-fission", "reopen-reactor") else 2
    expected_draft = {**DRAFT, "reactor_id": expected_reactor} if on_design else None
    if point["draft"] != expected_draft or point["workshop_open"] != on_design:
        raise ProtocolError("Original Fusion production draft or Workshop visibility differs")
    born = [row for row in world["units"] if row["prototype_id"] == DESIGN["slot"]]
    if born != ([BIRTH] if turn == 2 else []):
        raise ProtocolError("Original Fusion production birth does not link to the committed design")
    if point["produced_reactor_id"] != (point["design"]["reactor_id"] if born else None):
        raise ProtocolError("Original produced reactor does not link to the native design table")
    records = elements_by_id(point)
    if screen == "production-picker":
        expected = 0 if action == "highlight-design" else 3
        if (point["render"]["selected_column"] != expected or records["design-label"]["label"] != "SCOUT INFANTRY"
                or records["design-stats"]["label"] != "1-1-1*2" or records["design-turns"]["label"] != "15 TURNS"):
            raise ProtocolError("Original Fusion production picker selection differs")
    if action == "complete-production":
        if (human_base["x"], human_base["y"]) != (BIRTH["x"], BIRTH["y"]):
            raise ProtocolError("Original Fusion unit did not appear at its home tile")
        if point["map_selection"] != {"mode": 1, "unit_runtime_id": BIRTH["runtime_id"]}:
            raise ProtocolError("Original Fusion unit was not the active map selection")
        labels = ("selected-unit", "unit-stats", "home-base", "tile-coordinates", "production-notice")
        actual = tuple(records[key]["label"] for key in labels)
        if actual != ("SCOUT INFANTRY", "(1-1-1*2)", "GAIA'S LANDING", "(19,67)", BUILD_NOTICE):
            raise ProtocolError("Original Fusion completion HUD glyphs differ")
    elif screen == "map" and records:
        raise ProtocolError("Original Fusion production displayed its build notice before completion")


def validate_output(output):
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original Fusion production checkpoints are incomplete")
    for point, step in zip(trace, STEPS, strict=True):
        validate_point(point, step)
    points = {point["action"]: point for point in trace}
    expected = deepcopy(points["hold-scout"]["world"])
    city, = [row for row in expected["bases"] if row["runtime_id"] == BIRTH["home_base_id"]]
    city["raw_minerals"] = MINERALS["staged"]
    if points["stage-minerals"]["world"] != expected:
        raise ProtocolError("Original Fusion mineral fixture changed additional fields")
    identities = {row["runtime_id"]: (row["owner"], row["prototype_id"]) for row in points["initial"]["world"]["units"]}
    for point in trace:
        units = {row["runtime_id"]: (row["owner"], row["prototype_id"]) for row in point["world"]["units"]}
        if any(units.get(index) != identity for index, identity in identities.items()):
            raise ProtocolError("Original Fusion production lost a starting unit identity")
    if points["choose-fission"]["render"]["cost_minerals"] != 8 or points["choose-fusion"]["render"]["cost_minerals"] != 24:
        raise ProtocolError("Original Fusion production did not author the expected reactor quote")
    if points["confirm-production"]["render"]["turn_estimate"] != "TURNS: 15":
        raise ProtocolError("Original Fusion production natural turn estimate differs")
