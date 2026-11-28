"""Original Workshop first production input and checkpoint contract."""

from protocol import ProtocolError
from ui.workshop_creation_contract import FIXTURE as DESIGN_FIXTURE


ALGORITHM = "ui.design_workshop_first_production_trace.v1"
FIXTURE = {**DESIGN_FIXTURE, "mineral_store": "natural", "year_limit": 2104}
DESIGN_SLOT = 64
ACTIONS = (
    ("open-workshop", "u", 1),
    ("apply-laser", (295, 500), 1),
    ("close-workshop", (295, 524), 1),
    ("open-base", "Return", 1),
    ("open-production-picker", (187, 724), 1),
    ("highlight-laser", (241, 116), 1),
    ("confirm-production", (562, 516), 1),
    ("close-base", "Escape", 1),
    ("hold-human-units", None, 1),
    ("advance-turn-2102", None, 2),
    ("advance-turn-2103", None, 3),
    ("advance-turn-2104", None, 4),
    ("leave-milestone", (925, 759), 4),
    ("close-gallery", (925, 759), 4),
)


def validate_case(case):
    actions = [name for name, _, _ in ACTIONS]
    if case["algorithm"] != ALGORITHM or case["input"] != {"fixture": FIXTURE, "actions": actions}:
        raise ProtocolError("Unsupported original Workshop production fixture or control sequence")


def validate_output(output):
    trace = output["trace"]
    plan = [("initial", None, 1), *ACTIONS]
    if len(trace) != len(plan):
        raise ProtocolError("Original Workshop first production trace is missing checkpoints")
    prior_units = {row["runtime_id"]: (row["owner"], row["prototype_id"]) for row in trace[0]["world"]["units"]}
    for point, (name, _, turn) in zip(trace, plan, strict=True):
        world = point["world"]
        if point["action"] != name or world["turn"] != turn:
            raise ProtocolError(f"Original Workshop did not observe the {name} checkpoint")
        if [player["id"] for player in world["players"]] != list(range(1, 8)):
            raise ProtocolError("Original Workshop did not observe all seven factions")
        if [city["owner"] for city in sorted(world["bases"], key=lambda row: row["owner"])] != list(range(1, 8)):
            raise ProtocolError("Original Workshop first production requires one city per faction")
        actors = {row["runtime_id"]: (row["owner"], row["prototype_id"]) for row in world["units"]}
        if any(actors.get(index) != identity for index, identity in prior_units.items()):
            raise ProtocolError("An existing original unit identity changed during first production")
