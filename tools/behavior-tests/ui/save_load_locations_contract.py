"""Data contract for original Save/Load selector and summary locations."""

from pathlib import Path

from compare import read_json
from protocol import ProtocolError
from ui.workshop_quote_locations_contract import contains


ALGORITHM = "ui.save_load_locations.v1"
VIEWPORT = [1024, 768]
SOURCE_CASES = Path(__file__).resolve().parents[1] / "state_trace/cases/save-load.json"
CHECKPOINTS = {
    "save-dialog": ("save", "first-city"),
    "reopened-save": ("save", "cancelled-save"),
    "named-save": ("save", "cancelled-save"),
    "load-dialog": ("load", "held-human-unit"),
    "load-summary": ("load-summary", "held-human-unit"),
}


def validate_case(case):
    source, = read_json(SOURCE_CASES)["cases"]
    fixture = {**source["input"]["fixture"], "viewport": VIEWPORT}
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": fixture, "actions": source["input"]["actions"]}:
        raise ProtocolError("Unsupported original Save/Load location fixture or controls")
    return source


def validate_output(output):
    checkpoints = output["checkpoints"]
    if [point["checkpoint"] for point in checkpoints] != list(CHECKPOINTS):
        raise ProtocolError("Original Save/Load location checkpoints are incomplete")
    for point in checkpoints:
        if point["screen"] != CHECKPOINTS[point["checkpoint"]][0]:
            raise ProtocolError("Original Save/Load location screen differs from its checkpoint")
        locations = point["locations"]
        if locations["space"] != "viewport-pixels-top-left" or locations["size"] != VIEWPORT:
            raise ProtocolError("Original Save/Load locations require the declared viewport")
        seen = {}
        for element in locations["elements"]:
            identity, bounds, parent = (element[field] for field in ("id", "bounds", "parent"))
            if identity in seen or len(bounds) != 4 or not all(type(value) is int for value in bounds):
                raise ProtocolError("Original Save/Load locations contain an invalid element")
            if not contains([0, 0, *locations["size"]], bounds):
                raise ProtocolError("Original Save/Load element is outside the viewport")
            if parent is not None and (parent not in seen or not contains(seen[parent], bounds)):
                raise ProtocolError("Original Save/Load element is outside its parent")
            seen[identity] = bounds
