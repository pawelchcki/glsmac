"""Original Workshop retirement input and checkpoint contract."""

from protocol import ProtocolError
from ui.workshop_creation_contract import FIXTURE


ALGORITHM = "ui.design_workshop_retirement_trace.v1"
DESIGN_SLOT = 64
CONFIRMATION_MODAL = 2
ACTIONS = (
    ("open", "u", 1, None),
    ("apply-laser", (295, 500), 1, None),
    ("request-retirement", (728, 501), CONFIRMATION_MODAL, 0),
    ("accept-default-cancel", "Return", 1, None),
    ("request-retirement-again", (728, 501), CONFIRMATION_MODAL, 0),
    ("highlight-retire", "Down", CONFIRMATION_MODAL, 1),
    ("confirm-retirement", "Return", 1, None),
    ("done", (295, 524), 0, None),
    ("reopen", "u", 1, None),
    ("escape", "Escape", 0, None),
)


def validate_case(case):
    actions = [name for name, _, _, _ in ACTIONS]
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": FIXTURE, "actions": actions}:
        raise ProtocolError("Unsupported original Workshop retirement fixture or control sequence")


def validate_output(output):
    if [player["id"] for player in output["world"]["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Workshop did not observe all seven factions")
    plan = [("initial", None, 0, None), *ACTIONS]
    trace = output["trace"]
    if len(trace) != len(plan):
        raise ProtocolError("Original Workshop retirement trace is missing checkpoints")
    for point, (name, _, modal, selection) in zip(trace, plan, strict=True):
        if (point["action"] != name or point["modal_state"] != modal
                or (point["draft"] is not None) != bool(modal)
                or (point["render"] is not None) != bool(modal)):
            raise ProtocolError(f"Original Workshop did not observe the {name} checkpoint")
        if modal == CONFIRMATION_MODAL and point["render"].get("selected") != selection:
            raise ProtocolError(f"Original Workshop did not observe the {name} selection")
