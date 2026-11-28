"""Original Workshop Fission and researched Fusion selection and commit."""

from protocol import ProtocolError
from ui.workshop_component_locations_contract import DRAFT, FIXTURE as STOCK, SIZE
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_fusion_reactor.v1"
FIXTURE = {**STOCK, "viewport": SIZE, "added_starting_technology": "Fusion"}
TECHNOLOGIES = [6, 10]
REACTORS = ("FISSION PLANT", "FUSION REACTOR", None, None)
DESIGN = {"slot": 64, "name": "Scout Infantry", "chassis_id": 0, "weapon_id": 0, "armor_id": 0,
          "reactor_id": 2, "ability_flags": 0, "stored_cost": 3,
          "obsolete_for_player": False, "prototyped": True}
# The modal is 0 for the map, 1 for the Workshop, and 2 for the Reactor picker.
STEPS = (
    ("initial", None, 0, None, None),
    ("open-workshop", "u", 1, 64, 2),
    ("open-picker", (725, 215), 2, 64, 2),
    ("choose-fission", (295, 219), 1, 64, 1),
    ("reopen-on-fission", (725, 215), 2, 64, 1),
    ("hover-fusion", ("move", 401, 219), 2, 64, 1),
    ("cancel-fusion", "Escape", 1, 64, 1),
    ("reopen-before-fusion", (725, 215), 2, 64, 1),
    ("choose-fusion", (401, 219), 1, 64, 2),
    ("reopen-on-fusion", (725, 215), 2, 64, 2),
    ("dismiss-picker", "Escape", 1, 64, 2),
    ("apply", (295, 500), 1, 64, 2),
    ("leave", (295, 524), 0, None, None),
    ("reopen-workshop", "u", 1, 65, 2),
    ("reselect-design", (349, 728), 1, 64, 2),
    ("close", "Escape", 0, None, None),
)


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [step[0] for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Fusion Workshop fixture or controls")


def validate_point(point, step, committed):
    action, _, modal, slot, reactor = step
    expected_draft = {**DRAFT, "slot": slot, "reactor_id": reactor} if modal else None
    if (point["action"], point["modal_state"], point["draft"]) != (action, modal, expected_draft):
        raise ProtocolError(f"Unexpected original Fusion Workshop draft at {action}")
    if point["design"] != (DESIGN if committed else None):
        raise ProtocolError(f"Unexpected original Fusion Workshop committed design at {action}")
    records = elements_by_id(point)
    if modal == 2:
        options = [row for row in records.values() if row["role"] == "option"]
        if [(row["column"], row["label"]) for row in options] != list(enumerate(REACTORS)):
            raise ProtocolError("Original Fusion Workshop picker cell layout or text differs")
        selected = [row["column"] for row in options if row["selected"]]
        highlighted = [row["column"] for row in options if row["highlighted"]]
        if selected != [reactor - 1] or highlighted != [1 if action == "hover-fusion" else reactor - 1]:
            raise ProtocolError("Original Fusion Workshop picker focus differs")
        for column, label in enumerate(REACTORS[:2]):
            expected = [label, "POWER", str(column + 1)]
            keys = [f"reactor-{column}-{field}" for field in ("name", "power", "value")]
            if [records[key]["label"] for key in keys] != expected:
                raise ProtocolError("Original Fusion Workshop picker glyphs differ")
        if len(records) != 15 or any(f"reactor-{i}-art" not in records for i in range(4)):
            raise ProtocolError("Original Fusion Workshop picker geometry is incomplete")
    elif modal == 1:
        if point["render"]["cost_minerals"] != (24 if reactor == 2 else 8):
            raise ProtocolError("Original Fusion Workshop material quote differs")
        names = ("reactor-name", "reactor-power", "prototype-status", "design-stats")
        expected = (REACTORS[reactor - 1], f"POWER {reactor}", "PROTOTYPE COMPLETE",
                    "1-1-1*2" if reactor == 2 else "1-1-1")
        if tuple(records[key]["label"] for key in names) != expected:
            raise ProtocolError("Original Fusion Workshop card or preview glyphs differ")
    elif records or point["render"] is not None:
        raise ProtocolError("Original Workshop view stayed present after returning to the map")


def validate_output(output):
    world = output["world"]
    if world["turn"] != 1 or [row["id"] for row in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Fusion Workshop requires its seven-faction opening")
    human = [row for row in world["players"] if row["is_human"]]
    if [(row["id"], row["owned_tech_ids"]) for row in human] != [(1, TECHNOLOGIES)]:
        raise ProtocolError("Original Fusion starting technology was not observed")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original Fusion Workshop trace is incomplete")
    committed = False
    for step, point in zip(STEPS, trace, strict=True):
        committed = committed or step[0] == "apply"
        validate_point(point, step, committed)
    locations = {point["action"]: point["locations"] for point in trace}
    for one, two in (
        ("open-picker", "reopen-on-fusion"), ("reopen-on-fission", "reopen-before-fusion"),
        ("choose-fission", "cancel-fusion"), ("choose-fusion", "dismiss-picker"), ("apply", "reselect-design"),
    ):
        if locations[one] != locations[two]:
            raise ProtocolError(f"Original Fusion Workshop locations differ between {one} and {two}")
