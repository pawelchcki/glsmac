"""Original Needlejet Chassis and Special Ability selection and commit."""

from protocol import ProtocolError
from ui.workshop_component_locations_contract import DRAFT, FIXTURE as STOCK, SIZE
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_needlejet.v1"
FIXTURE = {**STOCK, "viewport": SIZE, "added_starting_technologies": ["DocAir", "Integ"]}
TECHNOLOGIES = [6, 37, 39]
AIR_SUPERIORITY = 32
HIGH_MORALE = 16384
DESIGN = {"slot": 65, "name": "Trained Gun Needlejet", "chassis_id": 5, "weapon_id": 0,
          "armor_id": 0, "reactor_id": 1, "ability_flags": HIGH_MORALE, "stored_cost": 3,
          "obsolete_for_player": False, "prototyped": True}
MODALS = {"map": 0, "workshop": 1, "chassis": 2, "ability": 2}
ABILITIES = ("NO SPECIAL ABILITY", "AIR SUPERIORITY: ATTACKS AIR UNITS", "HIGH MORALE: GAINS MORALE UPGRADE")
CHASSIS_LABELS = {(0, 0): "INFANTRY", (1, 0): "NEEDLEJET"}
# Native draft values are (slot, chassis ID, ability flags).
JET = (65, 5, AIR_SUPERIORITY)
INFANTRY = (65, 0, AIR_SUPERIORITY)
TRAINED_JET = (65, 5, HIGH_MORALE)
STEPS = (
    ("initial", None, "map", None),
    ("open-workshop", "u", "workshop", JET),
    ("open-chassis", (295, 215), "chassis", JET),
    ("choose-infantry", (295, 219), "workshop", INFANTRY),
    ("reopen-on-infantry", (295, 215), "chassis", INFANTRY),
    ("hover-needlejet", ("move", 295, 312), "chassis", INFANTRY),
    ("cancel-hover", "Escape", "workshop", INFANTRY),
    ("reopen-before-needlejet", (295, 215), "chassis", INFANTRY),
    ("choose-needlejet", (295, 312), "workshop", JET),
    ("reopen-on-needlejet", (295, 215), "chassis", JET),
    ("click-unlabelled", (404, 312), "workshop", JET),
    ("open-ability", (727, 309), "ability", JET),
    ("highlight-air-superiority", "Down", "ability", JET),
    ("highlight-high-morale", "Down", "ability", JET),
    ("choose-high-morale", "Return", "workshop", TRAINED_JET),
    ("apply-design", (295, 500), "workshop", TRAINED_JET),
    ("leave", (295, 524), "map", None),
    ("reopen-workshop", "u", "workshop", (66, 5, AIR_SUPERIORITY)),
    ("reselect-design", (349, 728), "workshop", TRAINED_JET),
    ("close", "Escape", "map", None),
)


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [row[0] for row in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Needlejet Workshop fixture")


def validate_point(point, step, committed):
    action, _, screen, draft = step
    native = dict(DRAFT, **dict(zip(("slot", "chassis_id", "ability_flags"), draft, strict=True))) if draft else None
    if (point["action"], point["screen"], point["modal_state"], point["draft"], point["design"]) != (
        action, screen, MODALS[screen], native, DESIGN if committed else None,
    ):
        raise ProtocolError(f"Original Needlejet Workshop native checkpoint differs at {action}")
    records = elements_by_id(point)
    if screen == "chassis":
        options = [row for row in records.values() if row["role"] == "option"]
        expected = [(row, col, CHASSIS_LABELS.get((row, col)))
                    for row, length in enumerate((5, 4)) for col in range(length)]
        if [(row["row"], row["column"], row["label"]) for row in options] != expected:
            raise ProtocolError("Original Needlejet Workshop Chassis options differ")
        selected = divmod(draft[1], 5)
        highlighted = (1, 0) if action == "hover-needlejet" else selected
        for field, value in (("selected", selected), ("highlighted", highlighted)):
            if [(row["row"], row["column"]) for row in options if row[field]] != [value]:
                raise ProtocolError(f"Original Needlejet Workshop {field} state differs")
        for r, domain, movement in ((0, "LAND", "1"), (1, "AIR", "8")):
            if (records[f"cell-{r}-0-domain"]["label"], records[f"cell-{r}-0-movement"]["label"]) != (domain, movement):
                raise ProtocolError("Original Needlejet Workshop Chassis movement glyphs differ")
    elif screen == "ability":
        options = [row for row in records.values() if row["role"] == "option"]
        selection = {"highlight-air-superiority": 1, "highlight-high-morale": 2}.get(action, 0)
        if [row["label"] for row in options] != list(ABILITIES) or [
            row["row"] for row in options if row["selected"]
        ] != [selection]:
            raise ProtocolError("Original Needlejet Workshop Ability selection differs")
        if any(records[f"option-{i}-cost"]["label"] != "COST: 1" for i in (1, 2)):
            raise ProtocolError("Original Needlejet Workshop displayed Ability costs differ")
    elif screen == "workshop":
        aircraft, trained = draft[1] == 5, draft[2] == HIGH_MORALE
        labels = ("NEEDLEJET" if aircraft else "INFANTRY", "HIGH MORALE:" if trained else "AIR SUPERIORITY:",
                  "1-1-10 TRAINED" if trained else "<1>-1-8 SAM" if aircraft else "<1>-1-1 SAM")
        if point["render"]["cost_minerals"] != (24 if aircraft else 8) or tuple(
            records[key]["label"] for key in ("chassis-name", "ability-name", "design-stats")
        ) != labels:
            raise ProtocolError("Original Needlejet Workshop card, quote, or stats differ")
        if records["chassis-movement"]["label"] != ("8" if aircraft else "LAND 1") or (
            aircraft and records["chassis-domain"]["label"] != "AIR"
        ):
            raise ProtocolError("Original Needlejet Workshop chassis card movement differs")
    elif records or point["render"] is not None:
        raise ProtocolError("Original Needlejet Workshop paint remains on the map")


def validate_output(output):
    world = output["world"]
    if world["turn"] != 1 or [row["id"] for row in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Needlejet Workshop requires all seven opening factions")
    human = [row for row in world["players"] if row["is_human"]]
    if [(row["id"], row["owned_tech_ids"]) for row in human] != [(1, TECHNOLOGIES)]:
        raise ProtocolError("Original Doctrine: Air Power starting tech fixture differs")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original Needlejet Workshop trace is incomplete")
    committed = False
    for step, point in zip(STEPS, trace, strict=True):
        committed = committed or step[0] == "apply-design"
        validate_point(point, step, committed)
    locations = {point["action"]: point["locations"] for point in trace}
    for first, second in (("open-chassis", "reopen-on-needlejet"), ("reopen-on-infantry", "reopen-before-needlejet"),
                          ("choose-needlejet", "click-unlabelled"), ("apply-design", "reselect-design")):
        if locations[first] != locations[second]:
            raise ProtocolError(f"Original Needlejet Workshop locations differ between {first} and {second}")
