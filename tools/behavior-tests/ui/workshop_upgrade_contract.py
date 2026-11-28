"""Original Workshop upgrade input and checkpoint contract."""

from protocol import ProtocolError
from ui.workshop_production_contract import FIXTURE as PRODUCTION_FIXTURE


ALGORITHM = "ui.design_workshop_upgrade_trace.v1"
FIXTURE = {**PRODUCTION_FIXTURE, "additional_starting_technology": "Indust", "energy_bonus": 100}
OLD_SLOT = 66
NEW_SLOT = 65
DESIGN_SLOTS = (64, NEW_SLOT, OLD_SLOT)
BIRTH_INDEX = 7
UPGRADE_QUOTE_SELECTIONS = {"request-upgrade": 0, "reopen-quote": 0, "highlight-confirm": 1}
ACTIONS = (
    ("open-workshop", "u", 1),
    ("open-weapon-picker", (294, 305), 1),
    ("select-laser", (400, 219), 1),
    ("apply-source-design", (295, 500), 1),
    ("close-workshop", (295, 524), 1),
    ("open-base", "Return", 1),
    ("open-production-picker", (187, 724), 1),
    ("highlight-source-production", (241, 116), 1),
    ("confirm-production", (562, 516), 1),
    ("close-base", "Escape", 1),
    ("hold-human-units", None, 1),
    ("advance-turn-2102", None, 2),
    ("advance-turn-2103", None, 3),
    ("advance-turn-2104", None, 4),
    ("reopen-workshop", "u", 4),
    ("select-built-design", (349, 728), 4),
    ("request-upgrade", (615, 524), 4),
    ("cancel-default", "Return", 4),
    ("reopen-quote", (615, 524), 4),
    ("highlight-confirm", "Down", 4),
    ("confirm-upgrade", "Return", 4),
    ("return-to-map", (295, 524), 4),
)


def validate_case(case):
    actions = [name for name, _, _ in ACTIONS]
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": FIXTURE, "actions": actions}:
        raise ProtocolError("Unsupported original Workshop upgrade fixture or control sequence")


def validate_output(output):
    trace = output["trace"]
    plan = [("initial", None, 1), *ACTIONS]
    if len(trace) != len(plan):
        raise ProtocolError("Original Workshop upgrade trace is missing checkpoints")
    original_units = {row["runtime_id"]: (row["owner"], row["prototype_id"])
                      for row in trace[0]["world"]["units"]}
    for point, (name, _, turn) in zip(trace, plan, strict=True):
        world = point["world"]
        if point["action"] != name or world["turn"] != turn:
            raise ProtocolError(f"Original Workshop did not observe the {name} checkpoint")
        if [player["id"] for player in world["players"]] != list(range(1, 8)):
            raise ProtocolError("Original Workshop did not observe all seven factions")
        if {city["owner"] for city in world["bases"]} != set(range(1, 8)):
            raise ProtocolError("Original Workshop did not observe a city for every faction")
        units = {row["runtime_id"]: (row["owner"], row["prototype_id"]) for row in world["units"]}
        if any(units.get(index) != identity for index, identity in original_units.items()):
            raise ProtocolError("An existing original unit identity changed during the upgrade")
        if name in UPGRADE_QUOTE_SELECTIONS and point["render"].get("selected") != UPGRADE_QUOTE_SELECTIONS[name]:
            raise ProtocolError(f"Original Workshop did not observe the {name} selection")
