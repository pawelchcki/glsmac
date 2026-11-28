"""Location schema for the original Workshop Upgrade quote."""

from protocol import ProtocolError
from ui.workshop_upgrade_contract import ACTIONS as UPGRADE_ACTIONS, FIXTURE as UPGRADE_FIXTURE


ALGORITHM = "ui.design_workshop_upgrade_locations.v1"
FIXTURE = {**UPGRADE_FIXTURE, "viewport": [1024, 768]}
CHECKPOINTS = {"request-upgrade": 0, "reopen-quote": 0, "highlight-confirm": 1}
ACTIONS = tuple(action for action in UPGRADE_ACTIONS if action[0] not in {"confirm-upgrade", "return-to-map"})


def validate_case(case):
    actions = [name for name, _, _ in ACTIONS]
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": FIXTURE, "actions": actions}:
        raise ProtocolError("Unsupported original Workshop quote location fixture or controls")


def contains(outer, inner):
    return outer[0] <= inner[0] < inner[2] <= outer[2] and outer[1] <= inner[1] < inner[3] <= outer[3]


def validate_locations(locations, selection):
    if locations["space"] != "viewport-pixels-top-left" or locations["size"] != FIXTURE["viewport"]:
        raise ProtocolError("Original Workshop quote locations require the declared viewport")
    known = {}
    for element in locations["elements"]:
        identity = element["id"]
        bounds = element["bounds"]
        parent = element["parent"]
        if identity in known or len(bounds) != 4 or not all(type(value) is int for value in bounds):
            raise ProtocolError("Original Workshop quote locations contain an invalid element")
        if not contains([0, 0, *locations["size"]], bounds):
            raise ProtocolError("Original Workshop quote element is outside the viewport")
        if parent is not None and (parent not in known or not contains(known[parent]["bounds"], bounds)):
            raise ProtocolError("Original Workshop quote element is outside its parent")
        known[identity] = element
    if [identity for identity in ("choice-0", "choice-1") if known[identity]["selected"]] != [f"choice-{selection}"]:
        raise ProtocolError("Original Workshop quote location selection differs from the observed choice")
    if known["choice-highlight"]["parent"] != f"choice-{selection}":
        raise ProtocolError("Original Workshop quote highlight is attached to the wrong choice")


def validate_output(output):
    checkpoints = output["checkpoints"]
    if [point["checkpoint"] for point in checkpoints] != list(CHECKPOINTS):
        raise ProtocolError("Original Workshop quote location checkpoints are incomplete")
    for point in checkpoints:
        selection = CHECKPOINTS[point["checkpoint"]]
        if point["quote"]["selected"] != selection:
            raise ProtocolError("Original Workshop quote selection differs from its checkpoint")
        validate_locations(point["locations"], selection)
