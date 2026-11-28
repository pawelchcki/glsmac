"""Bounded input and observation contract for the original Design Workshop."""

from protocol import ProtocolError


ALGORITHM = "ui.design_workshop_trace.v1"
SEED = 1
FIXTURE = {
    "faction": "GAIANS",
    "difficulty": "Citizen",
    "width": 40,
    "height": 80,
    "terrain": "flat-arid",
    "reference_rng_seed": SEED,
}
ACTIONS = {
    "open": "u",
    "select-stock-formers": (275, 728),
    "open-weapon-picker": (294, 305),
    "choose-hand-weapons": (295, 219),
    "apply": (295, 500),
    "cancel": (725, 524),
    "reopen": "u",
    "escape": "Escape",
}
MODAL_STATES = {
    "initial": 0, "open": 1, "select-stock-formers": 1, "open-weapon-picker": 2,
    "choose-hand-weapons": 1, "apply": 1, "cancel": 0, "reopen": 1, "escape": 0,
}
SEQUENCE = tuple(ACTIONS)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("Unknown original Workshop trace contract")
    data = case["input"]
    if set(data) != {"fixture", "actions"} or data["fixture"] != FIXTURE:
        raise ProtocolError("Unsupported original Workshop fixture")
    actions = data["actions"]
    if not isinstance(actions, list) or tuple(actions) != SEQUENCE:
        raise ProtocolError("Unsupported original Workshop control sequence")


def validate_output(output, data):
    trace = output["trace"]
    actions = ["initial", *data["actions"]]
    if not isinstance(trace, list) or len(trace) != len(actions):
        raise ProtocolError("Original Workshop did not observe the complete planned sequence")
    world = output["world"]
    if [player["id"] for player in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Workshop did not observe all seven factions")
    for action, point in zip(actions, trace, strict=True):
        modal = MODAL_STATES[action]
        if (point["action"] != action or point["modal_state"] != modal
                or point["workshop_open"] is not bool(modal)
                or (point["draft"] is not None) is not bool(modal)
                or (point["render"] is not None) is not bool(modal)):
            raise ProtocolError(f"Original Workshop missed its {action} checkpoint")
