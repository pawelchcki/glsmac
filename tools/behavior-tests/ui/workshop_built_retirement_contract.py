"""Original Retire confirmation for a built and currently produced Laser Squad."""

from dataclasses import dataclass

from protocol import ProtocolError
from ui.workshop_obsolete_contract import ACTIVE_DESIGN, PRODUCTION_CASE, UNIT
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_built_retirement.v1"
CREDITS = dict(zip(map(str, range(1, 8)), (14, 11, 13, 101, 11, 13, 13), strict=True))
CHOICES = ('NEVER MIND.', 'RETIRE "LASER SQUAD" DESIGN.')
WARNING = ('DO YOU WISH TO RETIRE THE "LASER SQUAD" DESIGN? 1 UNIT OF THAT',
           'TYPE STILL IN OPERATION WILL BE DISBANDED.')
STOCKPILE = -69


@dataclass(frozen=True)
class Step:
    action: str
    control: str | tuple[int, int] | None
    screen: str
    choice: int | None = None
    retired: bool = False


STEPS = (
    Step("built", None, "map"),
    Step("open-stock", "u", "workshop"),
    Step("select-built", (349, 728), "workshop"),
    Step("request-retire", (728, 501), "dialog", 0),
    Step("decline", "Return", "workshop"),
    Step("request-retire-again", (728, 501), "dialog", 0),
    Step("highlight-retire", "Down", "dialog", 1),
    Step("confirm-retire", "Return", "workshop", retired=True),
    Step("close-workshop", (295, 524), "map", retired=True),
)


def validate_case(case):
    inputs = {"production_case": PRODUCTION_CASE, "start_checkpoint": "close-gallery",
              "actions": [step.action for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != inputs:
        raise ProtocolError("Unsupported original built Retire fixture or controls")


def expected_draft(step):
    if step.screen == "map":
        return None
    default = step.action == "open-stock" or step.retired
    return {key: ACTIVE_DESIGN[key] for key in ("chassis_id", "armor_id", "reactor_id", "ability_flags")} | {
        "slot": 65 if step.action == "open-stock" else 64, "weapon_id": 0 if default else 1, "custom_name": "",
    }


def validate_point(point, step):
    world = point["world"]
    map_selection = {"mode": int(not step.retired or step.screen != "map"),
                     "unit_runtime_id": -1 if step.retired else 7}
    if (point["action"], world["turn"], point["modal_state"], point["workshop_open"], point["map_selection"]) != (
        step.action, 4, {"map": 0, "workshop": 1, "dialog": 2}[step.screen], step.screen != "map", map_selection,
    ):
        raise ProtocolError(f"Original built Retire year, screen, or selection differs at {step.action}")
    if point["design"] != (None if step.retired else ACTIVE_DESIGN) or point["draft"] != expected_draft(step):
        raise ProtocolError(f"Original built Retire active design or draft differs at {step.action}")
    if [row for row in world["units"] if row["prototype_id"] == 64] != ([] if step.retired else [UNIT]):
        raise ProtocolError("Original built Retire unit differs")
    human = [(row["id"], row["owned_tech_ids"]) for row in world["players"] if row["is_human"]]
    if human != [(1, [3])] or [row["id"] for row in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original built Retire lost a faction or its Applied Physics fixture")
    if point["energy"] != CREDITS:
        raise ProtocolError("Original built Retire treasury differs")
    base = point["human_base"]
    current = STOCKPILE if step.retired else 64
    if (base["runtime_id"], base["owner"], base["x"], base["y"], base["project_id"], base["raw_minerals"],
            point["queue"]) != (0, 1, 19, 67, current, 0, {"size": 0, "current": current, "waiting": []}):
        raise ProtocolError("Original built Retire project, mineral stock, or queue differs")
    records = elements_by_id(point)
    if step.screen == "dialog":
        choices = [r for r in records.values() if r["role"] == "option"]
        expected = ("CHIEF ENGINEER", *WARNING, "OK")
        if tuple(records[k]["label"] for k in ("caption", "warning-0", "warning-1", "ok-label")) != expected or (
            tuple(r["label"] for r in choices) != CHOICES
        ) or [i for i, r in enumerate(choices) if r["selected"]] != [step.choice]:
            raise ProtocolError("Original built Retire warning, choices, or painted focus differs")
    elif step.screen == "workshop":
        default = step.action == "open-stock" or step.retired
        status = ("DESIGNING NEW UNIT (SLOT #1)" if step.retired else
                  "DESIGNING NEW UNIT (SLOT #2)" if default else "EXAMINING PREVIOUS DESIGN")
        expected = ("SCOUT INFANTRY" if default else "LASER SQUAD", status, "RETIRE", "DONE",
                    "EMPTY SLOT #1" if step.retired else "1. LASER")
        if tuple(records[k]["label"] for k in ("preview", "status", "retire-label", "done-label",
                                               "design-card-label")) != expected:
            raise ProtocolError("Original built Retire Workshop card, preview, or controls differ")
        if not default and tuple(records[k]["label"] for k in ("in-use", "in-production")) != (
            "1 ACTIVE", "1 IN PRODUCTION",
        ):
            raise ProtocolError("Original built Retire design use counts differ")
    else:
        expected = ("SCOUT PATROL" if step.retired else "LASER SQUAD", "GAIA'S LANDING",
                    "STOCKPILE ENERGY" if step.retired else "LASER SQUAD", "MISSION YEAR 2104", "ENERGY: 14")
        if tuple(records[k]["label"] for k in ("map-unit", "map-base", "map-project", "year", "credits")) != expected:
            raise ProtocolError("Original built Retire painted map unit, project, or treasury differs")


def validate_output(output):
    points = output["trace"]
    if len(points) != len(STEPS):
        raise ProtocolError("Original built Retire trace is incomplete")
    initial = points[0]["world"]
    expected_after = {
        **initial,
        "units": [row for row in initial["units"] if row["runtime_id"] != 7],
        "bases": [dict(row, project_id=STOCKPILE) if row["owner"] == 1 else row for row in initial["bases"]],
    }
    for step, point in zip(STEPS, points, strict=True):
        validate_point(point, step)
        if point["world"] != (expected_after if step.retired else initial):
            raise ProtocolError("Original built Retire changed additional observed world fields")
