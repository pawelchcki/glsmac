"""Original Workshop Neural Grafting two-ability lifecycle contract."""

from protocol import ProtocolError
from ui.workshop_component_locations_contract import DRAFT, FIXTURE as STOCK, SIZE
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_neural_abilities.v1"
FIXTURE = {**STOCK, "viewport": SIZE, "added_starting_technologies": ["Neural", "Integ"]}
TECHNOLOGIES = [6, 37, 52]
HIGH_MORALE = 16384
TWO_ABILITIES = HIGH_MORALE | 4194304
DESIGN = {"slot": 64, "name": "Trained Infantry", "chassis_id": 0, "weapon_id": 0, "armor_id": 0,
          "reactor_id": 1, "ability_flags": TWO_ABILITIES, "stored_cost": 2,
          "obsolete_for_player": False, "prototyped": True}
PICKERS = ("ability-one", "ability-two")
MODALS = {"map": 0, "workshop": 1, "ability-one": 2, "ability-two": 2}
NONE = "NO SPECIAL ABILITY"
MORALE = "HIGH MORALE: GAINS MORALE UPGRADE"
POLICE = "NON-LETHAL METHODS: X2 POLICE POWERS"
ROWS = {"ability-one": (NONE, MORALE, POLICE), "ability-two": (NONE, POLICE)}
# Each step identifies the actual input, rendered surface, and native draft.
STEPS = (
    ("initial", None, "map", None, None),
    ("open", "u", "workshop", 64, 0),
    ("open-first", (725, 309), "ability-one", 64, 0),
    ("highlight-first", "Down", "ability-one", 64, 0),
    ("choose-first", "Return", "workshop", 64, HIGH_MORALE),
    ("open-second", (725, 404), "ability-two", 64, HIGH_MORALE),
    ("highlight-second", "Down", "ability-two", 64, HIGH_MORALE),
    ("cancel-second", (662, 426), "workshop", 64, HIGH_MORALE),
    ("reopen-second", (725, 404), "ability-two", 64, HIGH_MORALE),
    ("highlight-second-again", "Down", "ability-two", 64, HIGH_MORALE),
    ("choose-second", "Return", "workshop", 64, TWO_ABILITIES),
    ("open-second-with-two", (725, 404), "ability-two", 64, TWO_ABILITIES),
    ("escape-with-two", "Escape", "workshop", 64, TWO_ABILITIES),
    ("apply", (295, 500), "workshop", 64, TWO_ABILITIES),
    ("leave", (295, 524), "map", None, None),
    ("reopen", "u", "workshop", 65, 0),
    ("reselect-design", (349, 728), "workshop", 64, TWO_ABILITIES),
    ("close", "Escape", "map", None, None),
)


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [step[0] for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Neural Grafting Workshop fixture")


def validate_point(point, step, committed):
    action, _, surface, slot, flags = step
    state = None if slot is None else {**DRAFT, "slot": slot, "ability_flags": flags}
    if (point["action"], point["surface"], point["modal_state"], point["draft"]) != (
        action, surface, MODALS[surface], state
    ) or point["committed_design"] != (DESIGN if committed else None):
        raise ProtocolError(f"Unexpected original Workshop draft or committed design at {action}")
    records = elements_by_id(point)
    if surface in PICKERS:
        if any(name not in records for name in ("dialog", "title", "choices", "ok-label", "cancel-label")):
            raise ProtocolError("Original unlocked Ability picker is incomplete")
        options = [row for row in records.values() if row["role"] == "option"]
        if [row["label"] for row in options] != list(ROWS[surface]):
            raise ProtocolError("Original unlocked Ability choices differ")
        selection = [index for index, option in enumerate(options) if option["selected"]]
        if selection != [int(action.startswith("highlight-"))]:
            raise ProtocolError("Original unlocked Ability highlight differs")
        costs = [row["label"] for key, row in records.items() if key.endswith("-cost")]
        if costs != ["COST: 1"] * (len(options) - 1) or (
            records["title"]["label"], records["ok-label"]["label"], records["cancel-label"]["label"]
        ) != ("SELECT SPECIAL ABILITY", "OK", "CANCEL"):
            raise ProtocolError("Original unlocked Ability picker caption or costs differ")
    elif surface == "workshop":
        cost = 16 if flags == TWO_ABILITIES else 8
        labels = [
            "HIGH MORALE" if flags & HIGH_MORALE else "NONE",
            "NON-LETHAL METHODS" if flags == TWO_ABILITIES else "NONE",
        ]
        if point["render"]["cost_minerals"] != cost or [
            records[f"ability-{i}-name"]["label"].removesuffix(":") for i in (1, 2)
        ] != labels:
            raise ProtocolError("Original Workshop draft ability cards or quote differ")
    elif records or point["render"] is not None:
        raise ProtocolError("Closed original Workshop retained painted ability elements")


def validate_output(output):
    world = output["world"]
    if world["turn"] != 1 or [row["id"] for row in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original unlocked Ability trace requires the declared world")
    human = [row for row in world["players"] if row["is_human"]]
    if [(row["id"], row["owned_tech_ids"]) for row in human] != [(1, TECHNOLOGIES)]:
        raise ProtocolError("Original Neural Grafting technology fixture was not observed")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original Neural Grafting trace is incomplete")
    committed = False
    for point, step in zip(trace, STEPS, strict=True):
        committed = committed or step[0] == "apply"
        validate_point(point, step, committed)
    points = {point["action"]: point for point in trace}
    if not (points["open-second"]["locations"] == points["reopen-second"]["locations"]
            == points["open-second-with-two"]["locations"]):
        raise ProtocolError("Original Ability 2 reopened with different choices or highlight")
    if points["apply"]["locations"] != points["reselect-design"]["locations"]:
        raise ProtocolError("Original committed ability cards differ after reselecting")
