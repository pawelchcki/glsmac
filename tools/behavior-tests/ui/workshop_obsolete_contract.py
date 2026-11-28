"""Original Obsolete toggle and production eligibility for a built Laser Squad."""

from dataclasses import dataclass

from protocol import ProtocolError
from ui.workshop_persistence_contract import DESIGN as LASER
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_obsolete.v1"
PRODUCTION_CASE = "workshop-produce-first-laser-squad"
ACTIVE_DESIGN = dict(LASER, prototyped=True)
UNIT = {"runtime_id": 7, "owner": 1, "x": 19, "y": 67, "prototype_id": 64, "prototype_name": "Laser Squad",
        "damage": 0, "order_code": 0, "movement_spent": 0, "work": 0, "home_base_id": 0}
OPTIONS = ((64, "Laser Squad"), (2, "Scout Patrol"), (0, "Colony Pod"), (69, "Stockpile Energy"))
DRAFTS = {0: (17, "COLONY POD", "EXAMINING BASIC UNIT"), 64: (1, "LASER SQUAD", "EXAMINING PREVIOUS DESIGN"),
          65: (0, "SCOUT INFANTRY", "DESIGNING NEW UNIT (SLOT #2)")}


@dataclass(frozen=True)
class Step:
    action: str
    control: str | tuple[int, int] | None
    screen: str
    obsolete: bool = False
    draft_slot: int | None = None


STEPS = (
    Step("built", None, "map"),
    Step("before-base", "Return", "base"),
    Step("before-picker", (187, 724), "picker"),
    Step("close-before-picker", "Escape", "base"),
    Step("close-before-base", "Escape", "map"),
    Step("open-stock", "u", "workshop", draft_slot=65),
    Step("select-built", (349, 728), "workshop", draft_slot=64),
    Step("mark-obsolete", (509, 524), "workshop", True, 65),
    Step("close-obsolete", (295, 524), "map", True),
    Step("obsolete-base", "Return", "base", True),
    Step("obsolete-picker", (187, 724), "picker", True),
    Step("close-obsolete-picker", "Escape", "base", True),
    Step("close-obsolete-base", "Escape", "map", True),
    Step("reopen-stock", "u", "workshop", draft_slot=65),
    Step("choose-laser-again", (349, 728), "workshop", draft_slot=64),
    Step("mark-second", (509, 524), "workshop", True, 65),
    Step("select-obsolete-current", (205, 727), "workshop", True, 64),
    Step("apply-obsolete", (295, 500), "workshop", True, 64),
    Step("toggle-current", (509, 524), "workshop", draft_slot=0),
    Step("close-restored-workshop", (295, 524), "map"),
    Step("restored-base", "Return", "base"),
    Step("restored-picker", (187, 724), "picker"),
    Step("cancel-restored-picker", (665, 516), "base"),
    Step("finish-map", "Escape", "map"),
)


def validate_case(case):
    expected = {"production_case": PRODUCTION_CASE, "start_checkpoint": "close-gallery",
                "actions": [step.action for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original Obsolete fixture or controls")


def expected_draft(step):
    slot = step.draft_slot
    if slot is None:
        return None
    return {key: ACTIVE_DESIGN[key] for key in ("chassis_id", "armor_id", "reactor_id", "ability_flags")} | {
        "slot": slot, "weapon_id": DRAFTS[slot][0], "custom_name": "",
    }


def validate_point(point, step):
    world = point["world"]
    if (point["action"], world["turn"], point["modal_state"], point["workshop_open"], point["map_selection"]) != (
        step.action, 4, int(step.screen in ("picker", "workshop")), step.screen == "workshop", {"mode": 1, "unit_runtime_id": 7},
    ):
        raise ProtocolError(f"Original Obsolete year, mode, or selection differs at {step.action}")
    if point["design"] != dict(ACTIVE_DESIGN, obsolete_for_player=step.obsolete) or point["draft"] != expected_draft(step):
        raise ProtocolError(f"Original Obsolete design flag, committed fields, or draft differs at {step.action}")
    if [row for row in world["units"] if row["prototype_id"] == 64] != [UNIT]:
        raise ProtocolError("Original Obsolete existing Laser Squad differs")
    human = [(row["id"], row["owned_tech_ids"]) for row in world["players"] if row["is_human"]]
    if human != [(1, [3])] or [row["id"] for row in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Obsolete case lost a faction or the Applied Physics fixture")
    city = point["human_base"]
    if (city["runtime_id"], city["owner"], city["x"], city["y"], city["project_id"], city["raw_minerals"],
            point["queue"]) != (0, 1, 19, 67, 64, 0, {"size": 0, "current": 64, "waiting": []}):
        raise ProtocolError("Original Obsolete current construction or base queue differs")
    records = elements_by_id(point)
    if step.screen == "picker":
        picker = point["picker"]
        options = OPTIONS[1:] if step.obsolete else OPTIONS
        if tuple((row["native_id"], row["label"]) for row in picker["options"]) != options or (
            picker["selected_index"] != (-1 if step.obsolete else 0)
        ):
            raise ProtocolError("Original Obsolete native production offer or focus differs")
        available = [(row["native_id"], row["label"]) for row in records.values()
                     if row["role"] == "option" and row["occupied"]]
        if available != [(identity, label.upper()) for identity, label in options] or (
            ("focus-outline" in records) != (not step.obsolete)
        ):
            raise ProtocolError("Original Obsolete painted production offer or focus differs")
        if tuple(records[key]["label"] for key in ("ok-label", "cancel-label")) != ("OK", "CANCEL"):
            raise ProtocolError("Original Obsolete production picker footer differs")
    elif point["picker"] is not None:
        raise ProtocolError("Original Obsolete picker leaked outside its modal")
    if step.screen == "base" and tuple(records[k]["label"] for k in ("base-name", "active-project", "turns")) != (
        "GAIA'S LANDING", "LASER SQUAD", "TURNS: 16",
    ):
        raise ProtocolError("Original Obsolete active project preview differs")
    if step.screen == "workshop":
        obsolete_card = step.obsolete
        _, preview, status = DRAFTS[step.draft_slot]
        obsolete_design_selected = obsolete_card and step.draft_slot == 64
        if obsolete_design_selected:
            status = "DESIGNING NEW UNIT (SLOT #1)"
        labels = ("OBSOLETE (1)" if obsolete_card else "1. LASER", preview, status, "OBSOLETE", "APPLY", "DONE")
        if tuple(records[key]["label"] for key in ("design-card-label", "preview", "status", "obsolete-label",
                                                   "apply-label", "done-label")) != labels:
            raise ProtocolError(f"Original Obsolete Workshop card, preview, or control differs at {step.action}")
        if ("obsolete-preview-label" in records) != obsolete_design_selected:
            raise ProtocolError("Original Obsolete red preview marker differs")
        if obsolete_design_selected and tuple(records[key]["label"] for key in ("obsolete-preview-label", "in-use",
                                                                                  "in-production")) != (
            "OBSOLETE", "1 ACTIVE", "1 IN PRODUCTION",
        ):
            raise ProtocolError("Original Obsolete active and production counts differ")
    if step.screen == "map" and records["map-unit"]["label"] != "LASER SQUAD":
        raise ProtocolError("Original Obsolete map selection lacks its displayed Laser Squad")


def validate_output(output):
    points = output["trace"]
    if len(points) != len(STEPS):
        raise ProtocolError("Original Obsolete trace is incomplete")
    starting_world = points[0]["world"]
    for point, step in zip(points, STEPS, strict=True):
        validate_point(point, step)
        if point["world"] != starting_world:
            raise ProtocolError("Original Obsolete controls changed other observed world fields")
