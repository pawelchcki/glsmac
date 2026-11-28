"""Original Workshop save, intervening retirement, and restore contract."""

from copy import deepcopy

from protocol import ProtocolError
from ui.spatial import VIEWPORT_SPACE
from ui.workshop_creation_contract import FIXTURE as CREATION_FIXTURE
from ui.workshop_nested_locations_contract import inside


ALGORITHM = "ui.workshop_persistence.v1"
FILE_NAME = "LASER.SAV"
SIZE = [1024, 768]
FIXTURE = {**CREATION_FIXTURE, "viewport": SIZE, "save_filename": FILE_NAME}
DESIGN_SLOT = 64
DESIGN = {"slot": DESIGN_SLOT, "name": "Laser Squad", "chassis_id": 0, "weapon_id": 1, "armor_id": 0,
          "reactor_id": 1, "ability_flags": 0, "stored_cost": 2, "obsolete_for_player": False, "prototyped": False}
STEPS = (
    ("initial", None, "map"),
    ("open-workshop", "u", "workshop"),
    ("open-weapon-picker", (294, 305), "weapon-picker"),
    ("select-laser", (400, 219), "workshop"),
    ("apply-design", (295, 500), "workshop"),
    ("close-to-save", (295, 524), "map"),
    ("open-save", "ctrl+s", "save"),
    ("name-save", "type-filename", "save"),
    ("confirm-save", (441, 513), "map"),
    ("reopen-to-retire", "u", "workshop"),
    ("select-design-to-retire", (349, 728), "workshop"),
    ("request-retirement", (728, 501), "retirement"),
    ("highlight-retire-choice", "Down", "retirement"),
    ("confirm-retirement", "Return", "workshop"),
    ("close-after-retirement", (295, 524), "map"),
    ("hold-scout", "hold", "map"),
    ("open-load", "ctrl+l", "load"),
    ("choose-load-file", (425, 240), "load"),
    ("confirm-file-choice", (445, 512), "load-summary"),
    ("confirm-load", (356, 470), "map"),
    ("reopen-loaded-workshop", "u", "workshop"),
    ("select-restored-design", (349, 728), "workshop"),
    ("close-loaded-workshop", "Escape", "map"),
)
MEASUREMENTS = ("apply-design", "select-design-to-retire", "select-restored-design")
SUMMARY = ("DIFFICULTY LEVEL: CITIZEN", "MISSION YEAR 2101")
RESTORE_ACTION = "confirm-file-choice"
MODALS = {"map": 0, "workshop": 1, "weapon-picker": 2, "retirement": 2, "save": 1, "load": 1, "load-summary": 1}
WORKSHOP_SCREENS = {"workshop", "weapon-picker", "retirement"}


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [name for name, _, _ in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Workshop persistence fixture or controls")


def expected_world_relation(action):
    names = [name for name, _, _ in STEPS]
    if names.index("hold-scout") <= names.index(action) < names.index(RESTORE_ACTION):
        return "held-scout"
    return "restored" if names.index(action) >= names.index(RESTORE_ACTION) else "saved"


def held_scout(world):
    held = deepcopy(world)
    scouts = [unit for unit in held["units"] if unit["owner"] == 1]
    if len(scouts) != 1 or scouts[0]["prototype_name"] != "Scout Patrol" or scouts[0]["order_code"] != 0:
        raise ProtocolError("Original Workshop persistence requires one ready human Scout")
    scouts[0]["order_code"] = 2
    return held


def validate_geometry(locations):
    if locations["space"] != VIEWPORT_SPACE or locations["size"] != SIZE:
        raise ProtocolError("Unexpected original Workshop persistence coordinates")
    roles = {
        "workshop": "group", "roster-card": "option", "roster-name": "text",
        "roster-stats": "text", "preview-name": "text", "material-quote": "text", "prototype-quote": "text",
    }
    rows = locations["elements"]
    if {row["id"]: row["role"] for row in rows} != roles or len(rows) != len(roles):
        raise ProtocolError("Original Workshop design geometry is incomplete")
    seen = {}
    limits = [0, 0, *SIZE]
    for row in rows:
        parent = row["parent"]
        if parent is not None and parent not in seen:
            raise ProtocolError("Original Workshop element has no preceding parent")
        if not inside(row["bounds"], limits if parent is None else seen[parent]):
            raise ProtocolError("Original Workshop element is outside its parent")
        seen[row["id"]] = row["bounds"]


def validate_output(output):
    saved = output["saved_world"]
    if saved["turn"] != 1 or [player["id"] for player in saved["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Workshop persistence requires its seven-faction opening")
    if output["held_world"] != held_scout(saved) or output["restored_world"] != saved:
        raise ProtocolError("Original disk load did not restore the saved all-player world")
    if not output["save_unchanged"]:
        raise ProtocolError("Original private save file changed after it was first written")

    points = output["trace"]
    names = [name for name, _, _ in STEPS]
    if [(point["action"], point["screen"]) for point in points] != [(name, screen) for name, _, screen in STEPS]:
        raise ProtocolError("Original Workshop persistence checkpoints are incomplete")
    apply_index, retire_index, load_index = map(names.index, ("apply-design", "confirm-retirement", RESTORE_ACTION))
    files = {"name-save", "open-load", "choose-load-file"}
    related_geometry = []
    for index, point in enumerate(points):
        action = point["action"]
        if point["design"] != (DESIGN if apply_index <= index < retire_index or index >= load_index else None):
            raise ProtocolError(f"Original Workshop design row differs after {action}")
        if point["modal_state"] != MODALS[point["screen"]]:
            raise ProtocolError(f"Unexpected native modal after {action}")
        if (point["draft"] is not None) != (point["screen"] in WORKSHOP_SCREENS):
            raise ProtocolError(f"Unexpected original Workshop draft after {action}")
        if point["save_present"] is not (index >= names.index("confirm-save")):
            raise ProtocolError(f"Unexpected private save presence after {action}")
        if point["world_relation"] != expected_world_relation(action):
            raise ProtocolError(f"Unexpected native world relation after {action}")
        if point["filename"] != (FILE_NAME if action in files else None):
            raise ProtocolError(f"Unexpected original filename after {action}")
        if action in MEASUREMENTS:
            render = point["render"]
            if (point["draft"]["slot"] != DESIGN_SLOT or render["preview_name"] != "LASER SQUAD"
                    or render["cost_minerals"] != 16 or render["prototype_cost_minerals"] != 16):
                raise ProtocolError(f"Unexpected original Laser Squad preview after {action}")
            validate_geometry(point["locations"])
            related_geometry.append(point["locations"])
        elif point["locations"] is not None:
            raise ProtocolError(f"Unexpected original design geometry after {action}")
    if related_geometry[1] != related_geometry[2]:
        raise ProtocolError("Original reloaded design location differs from the saved design")
    summary = points[names.index("confirm-file-choice")]["render"]
    if (summary["difficulty"], summary["mission_year"]) != SUMMARY:
        raise ProtocolError("Original load summary did not identify the save")
