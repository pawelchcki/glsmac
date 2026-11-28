"""Original first-city map HUD input and location contract."""

from pathlib import Path

from compare import read_json
from protocol import ProtocolError
from ui.workshop_quote_locations_contract import contains


ALGORITHM = "ui.map_hud_locations.v1"
SOURCE_CASES = Path(__file__).resolve().parents[1] / "state_trace/cases/natural-startup.json"
VIEWPORT = [1024, 768]
ACTIONS = ("ready-scout", "hold-scout")
MODES = {"ready-scout": (1, 0, 0), "hold-scout": (0, -1, 2)}


def fixture():
    source, = read_json(SOURCE_CASES)["cases"]
    return {**source["input"]["fixture"], "viewport": VIEWPORT}


def validate_case(case):
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": fixture(), "actions": list(ACTIONS)}:
        raise ProtocolError("Unsupported original first-city map HUD fixture or controls")


def validate_output(output):
    points = output["checkpoints"]
    if [point["checkpoint"] for point in points] != list(ACTIONS):
        raise ProtocolError("Original map HUD location checkpoints are incomplete")
    for point in points:
        state = point["state"]
        world = state["world"]
        if world["turn"] != 1 or [player["id"] for player in world["players"]] != list(range(1, 8)):
            raise ProtocolError("Original map HUD location is outside its declared world")
        human = [unit for unit in world["units"] if unit["owner"] == 1]
        if len(human) != 1:
            raise ProtocolError("Original map HUD requires one human Scout")
        actual = (state["active_mode"], state["active_unit_runtime_id"], human[0]["order_code"])
        if actual != MODES[point["checkpoint"]]:
            raise ProtocolError("Original map HUD order or active selection differs")
        locations = point["locations"]
        if locations["space"] != "viewport-pixels-top-left" or locations["size"] != VIEWPORT:
            raise ProtocolError("Original map HUD geometry requires the declared viewport")
        seen = {}
        for element in locations["elements"]:
            identity, bounds, parent = (element[field] for field in ("id", "bounds", "parent"))
            if identity in seen or len(bounds) != 4 or not all(type(n) is int for n in bounds):
                raise ProtocolError("Original map HUD location contains an invalid element")
            if not contains([0, 0, *locations["size"]], bounds):
                raise ProtocolError("Original map HUD element is outside the viewport")
            if parent is not None and (parent not in seen or not contains(seen[parent], bounds)):
                raise ProtocolError("Original map HUD element is outside its parent")
            seen[identity] = bounds
