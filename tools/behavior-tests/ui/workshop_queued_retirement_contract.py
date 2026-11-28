"""A built Laser Squad retirement with both matching and unrelated waiting projects."""

from dataclasses import dataclass

from protocol import ProtocolError
from ui.workshop_built_retirement_contract import (
    ACTIVE_DESIGN, CHOICES, CREDITS, PRODUCTION_CASE, STOCKPILE, UNIT, WARNING, expected_draft,
)
from ui.workshop_obsolete_contract import OPTIONS
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_queued_retirement.v1"
ITEM_NAMES = {64: "LASER SQUAD", 2: "SCOUT PATROL", 0: "COLONY POD"}
FULL = (64, 2, 0)
SURVIVING = (2, 0)
FOOTER = ("help", "ok", "replace", "insert", "delete", "cancel")


@dataclass(frozen=True)
class Step:
    action: str
    control: str | tuple[int, int] | None
    screen: str
    waiting: tuple[int, ...] = ()
    choice: int | None = None
    row_focus: int | None = None
    retired: bool = False


STEPS = (
    Step("built", None, "map"),
    Step("open-base", "Return", "city"),
    Step("open-queue", (188, 584), "queue", choice=2, row_focus=1),
    Step("select-laser", (241, 120), "queue", choice=0, row_focus=1),
    Step("insert-laser", (562, 516), "queue", (64,), 0, 2),
    Step("select-scout", (376, 120), "queue", (64,), 1, 2),
    Step("insert-scout", (562, 516), "queue", (64, 2), 1, 3),
    Step("select-pod", (511, 120), "queue", (64, 2), 2, 3),
    Step("insert-pod", (562, 516), "queue", FULL, 2, 4),
    Step("accept-queue", (356, 516), "city", FULL),
    Step("close-base", "Escape", "map", FULL),
    Step("open-stock", "u", "workshop", FULL),
    Step("select-built", (349, 728), "workshop", FULL),
    Step("request-retire", (728, 501), "dialog", FULL, 0),
    Step("highlight-retire", "Down", "dialog", FULL, 1),
    Step("confirm-retire", "Return", "workshop", SURVIVING, retired=True),
    Step("close-workshop", (295, 524), "map", SURVIVING, retired=True),
    Step("reopen-city", (528, 205), "city", SURVIVING, retired=True),
    Step("reopen-queue", (188, 584), "queue", SURVIVING, 1, 3, True),
    Step("cancel-reopened", (768, 516), "city", SURVIVING, retired=True),
    Step("finish-map", "Escape", "map", SURVIVING, retired=True),
)


def validate_case(case):
    expected = {"production_case": PRODUCTION_CASE, "start_checkpoint": "close-gallery",
                "actions": [step.action for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original queued Retire fixture or controls")


def validate_native(point, step):
    world = point["world"]
    mode = int(not step.retired or step.screen == "workshop")
    modal = {"map": 0, "city": 0, "queue": 1, "workshop": 1, "dialog": 2}[step.screen]
    shop_open = step.screen in ("workshop", "dialog")
    if (point["action"], world["turn"], point["modal_state"], point["workshop_open"], point["map_selection"]) != (
        step.action, 4, modal, shop_open, {"mode": mode, "unit_runtime_id": -1 if step.retired else 7},
    ):
        raise ProtocolError(f"Original queued Retire year, screen, or selection differs at {step.action}")
    if point["design"] != (None if step.retired else ACTIVE_DESIGN) or (
        point["draft"] != (expected_draft(step) if shop_open else None)
    ):
        raise ProtocolError("Original queued Retire tracked design or draft differs")
    if [row for row in world["units"] if row["prototype_id"] == 64] != ([] if step.retired else [UNIT]):
        raise ProtocolError("Original queued Retire built unit differs")
    human = [(p["id"], p["owned_tech_ids"]) for p in world["players"] if p["is_human"]]
    if human != [(1, [3])] or [p["id"] for p in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original queued Retire lost a faction or the Applied Physics fixture")
    city = point["human_base"]
    project = STOCKPILE if step.retired else 64
    if (city["runtime_id"], city["owner"], city["x"], city["y"], city["project_id"], city["raw_minerals"],
            point["queue"], point["energy"]) != (
        0, 1, 19, 67, project, 0, {"size": len(step.waiting), "current": project, "waiting": list(step.waiting)}, CREDITS,
    ):
        raise ProtocolError(f"Original queued Retire queue, base project, or treasury differs at {step.action}")
    if sorted(row["owner"] for row in point["rival_queues"]) != list(range(2, 8)):
        raise ProtocolError("Original queued Retire lost a rival queue")
    if step.screen == "queue":
        active = OPTIONS[1:] if step.retired else OPTIONS
        picker = point["picker"]
        if (picker["selected_index"], tuple((r["native_id"], r["label"]) for r in picker["options"])) != (
            step.choice, active,
        ):
            raise ProtocolError("Original queued Retire picker rows or selected option differ")
    elif point["picker"] is not None:
        raise ProtocolError("Original queued Retire picker leaked outside of its modal")


def validate_paint(point, step):
    records = elements_by_id(point)
    if step.screen in ("city", "queue"):
        labels = ("GAIA'S LANDING", "STOCKPILE ENERGY" if step.retired else "LASER SQUAD", "QUEUE")
        if tuple(records[key]["label"] for key in ("base-name", "base-project", "queue-label")) != labels:
            raise ProtocolError("Original queued Retire city project or queue control differs")
        for index in range(8):
            row = records[f"waiting-{index + 1}"]
            project = step.waiting[index] if index < len(step.waiting) else None
            if (row["native_id"], row["label"], row["selected"]) != (
                project, f"{index + 1}. {ITEM_NAMES.get(project, 'EMPTY SLOT')}", index + 1 == step.row_focus,
            ):
                raise ProtocolError("Original queued Retire waiting label or highlight differs")
    if step.screen == "queue":
        options = [r for r in records.values() if r["role"] == "option"]
        if len(options) != 20 or [r["native_id"] for r in options if r["occupied"]] != (
            [2, 0, 69] if step.retired else [64, 2, 0, 69]
        ) or [i for i, r in enumerate(options) if r["selected"]] != [step.choice]:
            raise ProtocolError("Original queued Retire painted option availability differs")
        if tuple(records[f"queue-{name}-label"]["label"] for name in FOOTER) != tuple(x.upper() for x in FOOTER):
            raise ProtocolError("Original queued Retire picker footer differs")
    elif step.screen == "dialog":
        options = [r for r in records.values() if r["role"] == "option"]
        if tuple(records[k]["label"] for k in ("caption", "warning-0", "warning-1", "ok-label")) != (
            "CHIEF ENGINEER", *WARNING, "OK",
        ) or tuple(r["label"] for r in options) != CHOICES or [i for i, r in enumerate(options) if r["selected"]] != [step.choice]:
            raise ProtocolError("Original queued Retire warning or decision differs")
    elif step.screen == "workshop":
        card = "EMPTY SLOT #1" if step.retired else "1. LASER"
        preview = "SCOUT INFANTRY" if step.retired or step.action == "open-stock" else "LASER SQUAD"
        if tuple(records[k]["label"] for k in ("design-card-label", "preview", "retire-label", "done-label")) != (
            card, preview, "RETIRE", "DONE",
        ):
            raise ProtocolError("Original queued Retire Workshop paint differs")
    elif step.screen == "map":
        labels = ("GAIA'S LANDING", "STOCKPILE ENERGY" if step.retired else "LASER SQUAD", "MISSION YEAR 2104", "ENERGY: 14")
        if tuple(records[k]["label"] for k in ("map-base", "map-project", "year", "credits")) != labels:
            raise ProtocolError("Original queued Retire map project, year, or credits differ")


def validate_output(output):
    points = output["trace"]
    if len(points) != len(STEPS):
        raise ProtocolError("Original queued Retire trace is incomplete")
    start = points[0]
    after = {
        **start["world"],
        "units": [row for row in start["world"]["units"] if row["runtime_id"] != 7],
        "bases": [dict(row, project_id=STOCKPILE) if row["owner"] == 1 else row for row in start["world"]["bases"]],
    }
    for point, step in zip(points, STEPS, strict=True):
        validate_native(point, step)
        validate_paint(point, step)
        if point["world"] != (after if step.retired else start["world"]) or point["rival_queues"] != start["rival_queues"]:
            raise ProtocolError("Original queued Retire changed additional observed world or rival queue fields")
