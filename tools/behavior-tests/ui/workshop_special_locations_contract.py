"""Original Workshop Reactor and Special Ability location contract."""

from protocol import ProtocolError
from ui.spatial import VIEWPORT_SPACE
from ui.workshop_component_locations_contract import DRAFT, FIXTURE, SIZE
from ui.workshop_nested_locations_contract import inside


ALGORITHM = "ui.workshop_special_locations.v1"
SPECIAL_ONE = "ability-choice"
SPECIAL_TWO = "ability-prerequisite"
REACTOR = "reactor-picker"
SCREEN_MODAL = {"map": 0, "workshop": 1, REACTOR: 2, SPECIAL_ONE: 2, SPECIAL_TWO: 2}
ABILITY_WARNING = (
    "WE CANNOT DESIGN UNITS WITH TWO SPECIAL ABILITIES UNTIL WE HAVE",
    "RESEARCHED NEURAL GRAFTING.",
)
STEPS = (
    ("initial", None, "map"),
    ("open", "u", "workshop"),
    ("open-reactor", (726, 215), REACTOR),
    ("hover-reactor-second", ("move", 402, 220), REACTOR),
    ("cancel-reactor", "Escape", "workshop"),
    ("reopen-reactor", (726, 215), REACTOR),
    ("click-reactor-second", (402, 220), "workshop"),
    ("reopen-reactor-for-fission", (726, 215), REACTOR),
    ("select-fission", (294, 219), "workshop"),
    ("open-ability-one", (725, 309), SPECIAL_ONE),
    ("cancel-ability-one", (662, 415), "workshop"),
    ("reopen-ability-one", (725, 309), SPECIAL_ONE),
    ("select-no-ability", (360, 414), "workshop"),
    ("open-ability-two", (725, 404), SPECIAL_TWO),
    ("cancel-ability-two", "Escape", "workshop"),
    ("reopen-ability-two", (725, 404), SPECIAL_TWO),
    ("dismiss-ability-warning", (510, 462), "workshop"),
    ("close", "Escape", "map"),
)


def validate_case(case):
    expected = {"fixture": {**FIXTURE, "viewport": SIZE}, "actions": [step[0] for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Workshop Reactor and Ability fixture or controls")


def elements_by_id(point):
    location = point["locations"]
    if location["space"] != VIEWPORT_SPACE or location["size"] != SIZE:
        raise ProtocolError("Invalid original Workshop Reactor and Ability viewport")
    seen = {}
    for record in location["elements"]:
        parent = record["parent"]
        limits = [0, 0, *SIZE] if parent is None else seen.get(parent, {}).get("bounds")
        if record["id"] in seen or limits is None or not inside(record["bounds"], limits):
            raise ProtocolError("Invalid original Workshop element bounds or parent")
        seen[record["id"]] = record
    return seen


def validate_reactor(point, records):
    options = [row for row in records.values() if row["role"] == "option"]
    if [(row["id"], row["label"], row["selected"]) for row in options] != [
        (f"reactor-{column}", "FISSION PLANT" if column == 0 else None, column == 0) for column in range(4)
    ]:
        raise ProtocolError("Original Workshop Reactor cell positions or labels differ")
    focused = 1 if point["action"] == "hover-reactor-second" else 0
    if [row["id"] for row in options if row["highlighted"]] != [f"reactor-{focused}"]:
        raise ProtocolError("Original Workshop Reactor painted focus differs")
    if set(records) != {"picker-frame", "reactor-0", "reactor-1", "reactor-2", "reactor-3", "reactor-name",
                         "reactor-power", "reactor-value", "reactor-art-0", "reactor-art-1", "reactor-art-2",
                         "reactor-art-3"}:
        raise ProtocolError("Incomplete original Workshop Reactor surface")
    if [records[key]["label"] for key in ("reactor-name", "reactor-power", "reactor-value")] != [
        "FISSION PLANT", "POWER", "1",
    ]:
        raise ProtocolError("Original Workshop Reactor glyphs differ")


def validate_point(point):
    screen = point["screen"]
    records = elements_by_id(point)
    if point["modal_state"] != SCREEN_MODAL[screen] or point["draft"] != (DRAFT if screen != "map" else None):
        raise ProtocolError("Original Workshop Reactor or Ability changed the modal or draft unexpectedly")
    if screen == REACTOR:
        validate_reactor(point, records)
    elif screen == SPECIAL_ONE:
        if set(records) != {"dialog", "title-panel", "title", "ability-row", "ability-selection", "ability-label",
                            "ok", "ok-label", "cancel", "cancel-label"}:
            raise ProtocolError("Incomplete original Special Ability selector")
        if (records["title"]["label"] != "SELECT SPECIAL ABILITY" or not records["ability-row"]["selected"]
                or records["ability-label"]["label"] != "NO SPECIAL ABILITY"
                or records["ok-label"]["label"] != "OK" or records["cancel-label"]["label"] != "CANCEL"):
            raise ProtocolError("Unexpected original Special Ability text or selection")
    elif screen == SPECIAL_TWO:
        if set(records) != {"dialog", "title-panel", "title", "portrait", "body-panel", "line-1", "line-2", "ok", "ok-label"}:
            raise ProtocolError("Incomplete original Special Ability prerequisite warning")
        if (records["title"]["label"] != "CHIEF ENGINEER" or records["ok-label"]["label"] != "OK"
                or (records["line-1"]["label"], records["line-2"]["label"]) != ABILITY_WARNING):
            raise ProtocolError("Unexpected original Neural Grafting warning text")
    elif records:
        raise ProtocolError("Closed original Reactor or Ability surface retained painted elements")


def validate_output(output):
    world = output["world"]
    if world["turn"] != 1 or [player["id"] for player in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Workshop Reactor and Ability fixture requires its seven-faction opening")
    if [(point["action"], point["screen"]) for point in output["trace"]] != [
        (action, screen) for action, _, screen in STEPS
    ]:
        raise ProtocolError("Original Workshop Reactor and Ability trace is incomplete")
    for point in output["trace"]:
        validate_point(point)
        if point["world_and_prototypes_unchanged"] is not True:
            raise ProtocolError("Original Workshop Reactor or Ability changed the world or active designs")
    locations = {point["action"]: point["locations"] for point in output["trace"]}
    for suffix in ("reactor", "ability-one", "ability-two"):
        if locations[f"open-{suffix}"] != locations[f"reopen-{suffix}"]:
            raise ProtocolError("Original Workshop surface differed after reopening")
    if locations["open-reactor"] != locations["reopen-reactor-for-fission"]:
        raise ProtocolError("Original Workshop Reactor pickup differed after the unlabelled-cell click")
