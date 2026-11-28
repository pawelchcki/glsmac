"""Input and checkpoint shape for the original Workshop prototype-creation trace."""

from protocol import ProtocolError
from ui.workshop_trace_contract import FIXTURE as STOCK_FIXTURE


ALGORITHM = "ui.design_workshop_creation_trace.v1"
FIXTURE = {
    **STOCK_FIXTURE,
    "starting_technology_override": {"from": "Ecology", "to": "Physic"},
}
ACTIONS = {
    "open": ("u", 1),
    "open-weapon-picker": ((294, 305), 2),
    "select-laser": ((400, 219), 1),
    "apply": ((295, 500), 1),
    "done": ((295, 524), 0),
    "reopen": ("u", 1),
    "escape": ("Escape", 0),
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": FIXTURE, "actions": list(ACTIONS)}:
        raise ProtocolError("Unsupported original Workshop creation fixture or control sequence")


def validate_output(output):
    expected = [("initial", 0), *((name, modal) for name, (_, modal) in ACTIONS.items())]
    if [(point["action"], point["modal_state"]) for point in output["trace"]] != expected:
        raise ProtocolError("Original Workshop creation checkpoint sequence is incomplete")
    if [player["id"] for player in output["world"]["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Workshop did not observe all seven factions")
    for point in output["trace"]:
        for field in ("draft", "render"):
            if (point[field] is not None) != bool(point["modal_state"]):
                raise ProtocolError(f"Original Workshop is missing {field} after {point['action']}")
