"""Original Workshop Chassis and Armor picker location contract."""

from protocol import ProtocolError
from ui.spatial import VIEWPORT_SPACE
from ui.workshop_nested_locations_contract import inside
from ui.workshop_trace_contract import FIXTURE


ALGORITHM = "ui.workshop_component_locations.v1"
SIZE = [1024, 768]
DRAFT = {"slot": 64, "chassis_id": 0, "weapon_id": 0, "armor_id": 0,
         "reactor_id": 1, "ability_flags": 0, "custom_name": ""}
ROW_LENGTHS = {"chassis": (5, 4), "armor": (5, 5, 4)}
CAPTIONS = {"chassis": ("INFANTRY", "LAND", "1"), "armor": ("NO ARMOR", "SHIELDING", "1")}
# Each step specifies its real input, expected native modal, and rendered picker.
STEPS = (
    ("initial", None, 0, None),
    ("open-workshop", "u", 1, None),
    ("open-chassis", (294, 215), 2, "chassis"),
    ("hover-chassis-next", ("move", 402, 220), 2, "chassis"),
    ("cancel-chassis", "Escape", 1, None),
    ("reopen-chassis", (294, 215), 2, "chassis"),
    ("dismiss-chassis", "Escape", 1, None),
    ("open-armor", (294, 404), 2, "armor"),
    ("hover-armor-next", ("move", 402, 220), 2, "armor"),
    ("cancel-armor", "Escape", 1, None),
    ("reopen-armor", (294, 404), 2, "armor"),
    ("dismiss-armor", "Escape", 1, None),
    ("close-workshop", "Escape", 0, None),
)


def validate_case(case):
    expected = {"fixture": {**FIXTURE, "viewport": SIZE}, "actions": [step[0] for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Workshop component fixture or controls")


def validate_picker(point):
    kind = point["picker"]
    location = point["locations"]
    if location["space"] != VIEWPORT_SPACE or location["size"] != SIZE:
        raise ProtocolError("Unexpected original Workshop component coordinates")
    rows = location["elements"]
    if kind is None:
        if rows:
            raise ProtocolError("Closed Workshop component picker still has elements")
        return

    if not rows:
        raise ProtocolError("Open Workshop component picker has no elements")
    frame = rows[0]
    if (frame["id"], frame["role"], frame["parent"], frame["measurement"]) != (
        "picker-frame", "panel", None, "visible-painted-frame"
    ) or not inside(frame["bounds"], [0, 0, *SIZE]):
        raise ProtocolError("Invalid original Workshop component frame")
    if [(row["row"], row["column"]) for row in rows if row["role"] == "option"] != [
        (row, column) for row, size in enumerate(ROW_LENGTHS[kind]) for column in range(size)
    ]:
        raise ProtocolError("Original Workshop component slots are incomplete")
    seen = {frame["id"]: frame["bounds"]}
    for row in rows[1:]:
        identity, parent = row["id"], row["parent"]
        if identity in seen or parent not in seen or not inside(row["bounds"], seen[parent]):
            raise ProtocolError("Original Workshop component element falls outside its parent")
        seen[identity] = row["bounds"]

    cells = [row for row in rows if row["role"] == "option"]
    if any(row["parent"] != "picker-frame" or row["measurement"] != "visible-painted-frame" for row in cells):
        raise ProtocolError("Invalid original Workshop component cell frames")
    highlighted = [row["id"] for row in cells if row["highlighted"]]
    if highlighted != ["cell-0-1" if point["action"].startswith("hover-") else "cell-0-0"]:
        raise ProtocolError("Original Workshop component hover highlight differs")
    if [row["id"] for row in cells if row["selected"]] != ["cell-0-0"]:
        raise ProtocolError("Original Workshop draft selection differs")
    if [row["label"] for row in cells] != [CAPTIONS[kind][0], *([None] * (len(cells) - 1))]:
        raise ProtocolError("Original displayed Workshop component option name differs")
    glyphs = [row for row in rows if row["role"] == "text"]
    if [row["label"] for row in glyphs] != list(CAPTIONS[kind]) or any(
        row["parent"] != "cell-0-0" or row["measurement"] != "glyph-pixels" for row in glyphs
    ):
        raise ProtocolError("Invalid original Workshop component labels")
    icons = [row for row in rows if row["role"] == "image"]
    expected_icons = [row["id"] for row in cells[1:]] if kind == "armor" else []
    if [row["parent"] for row in icons] != expected_icons or any(
        row["measurement"] != "painted-illustration-pixels" for row in icons
    ):
        raise ProtocolError("Invalid original Workshop component silhouettes")
    if len(rows) != 1 + len(cells) + len(glyphs) + len(icons):
        raise ProtocolError("Unexpected original Workshop component element type")


def validate_output(output):
    if [player["id"] for player in output["world"]["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Workshop component case requires seven factions")
    points = output["trace"]
    if [(p["action"], p["modal_state"], p["picker"]) for p in points] != [
        (action, modal, picker) for action, _, modal, picker in STEPS
    ]:
        raise ProtocolError("Original Workshop component checkpoints are incomplete")
    for point in points:
        if point["draft"] != (DRAFT if point["modal_state"] else None) or not point["designs_unchanged"]:
            raise ProtocolError("Original Workshop component peek changed the native draft or designs")
        validate_picker(point)
    by_action = {point["action"]: point["locations"] for point in points}
    for kind in ROW_LENGTHS:
        if by_action[f"open-{kind}"] != by_action[f"reopen-{kind}"]:
            raise ProtocolError("Original Workshop component picker did not restore its initial highlight")
