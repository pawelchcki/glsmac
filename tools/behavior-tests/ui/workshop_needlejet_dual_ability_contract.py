"""Original Needlejet ability composition, draft fork, and same-process Save/Load."""

from dataclasses import dataclass

from protocol import ProtocolError
from ui.workshop_component_locations_contract import DRAFT, FIXTURE as STOCK, SIZE
from ui.workshop_geometry_contract import card_frame
from ui.workshop_needlejet_contract import ABILITIES, AIR_SUPERIORITY, HIGH_MORALE
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_needlejet_dual_ability.v1"
FILE_NAME = "TRACE.SAV"
FIXTURE = {**STOCK, "viewport": SIZE, "added_starting_technologies": ["DocAir", "Integ", "Neural"],
           "save_filename": FILE_NAME}
TECHNOLOGIES = [6, 37, 39, 52]
BOTH = AIR_SUPERIORITY | HIGH_MORALE
BASE = {"chassis_id": 5, "weapon_id": 0, "armor_id": 0, "reactor_id": 1, "obsolete_for_player": False, "prototyped": True}
STOCK_JET = dict(BASE, slot=64, name="Gun Needlejet", ability_flags=0, stored_cost=2)
DUAL_JET = dict(BASE, slot=65, name="Trained Gun Tactical", ability_flags=BOTH, stored_cost=4)
SINGLE_JET = dict(BASE, slot=66, name="Gun Tactical", ability_flags=AIR_SUPERIORITY, stored_cost=3)
ROWS = {"ability-one": ABILITIES, "ability-two": (ABILITIES[0], ABILITIES[2])}
SELECTORS = {"save-dialog": "save-dialog", "named-save": "named-save", "open-load": "load-dialog", "load-dialog": "load-dialog",
             "load-summary": "load-summary"}
WORLD_SNAPSHOTS = ("opening-map", "confirm-save", "apply-single", "load-summary", "select-restored")


@dataclass(frozen=True)
class Step:
    action: str
    control: str | tuple[int, int] | None
    screen: str
    slot: int | None = None
    flags: int | None = None
    selection: int | None = None


STEPS = (
    Step("opening-map", None, "map"),
    Step("open", "u", "workshop", 65, AIR_SUPERIORITY),
    Step("open-first", (725, 309), "ability-one", 65, AIR_SUPERIORITY, 0),
    Step("cancel-first", "Escape", "workshop", 65, AIR_SUPERIORITY),
    Step("open-second", (725, 404), "ability-two", 65, AIR_SUPERIORITY, 0),
    Step("highlight-second", "Down", "ability-two", 65, AIR_SUPERIORITY, 1),
    Step("cancel-second", (662, 426), "workshop", 65, AIR_SUPERIORITY),
    Step("reopen-second", (725, 404), "ability-two", 65, AIR_SUPERIORITY, 0),
    Step("highlight-again", "Down", "ability-two", 65, AIR_SUPERIORITY, 1),
    Step("choose-second", "Return", "workshop", 65, BOTH),
    Step("apply-both", (295, 500), "workshop", 65, BOTH),
    Step("done", (295, 524), "map"),
    Step("reopen", "u", "workshop", 66, AIR_SUPERIORITY),
    Step("reselect", (349, 728), "workshop", 65, BOTH),
    Step("leave-for-save", (295, 524), "map"),
    Step("save-dialog", "ctrl+s", "save"),
    Step("named-save", "type-save-name", "save"),
    Step("confirm-save", (441, 513), "map"),
    Step("reopen-to-edit", "u", "workshop", 66, AIR_SUPERIORITY),
    Step("select-saved", (349, 728), "workshop", 65, BOTH),
    Step("edit-second", (725, 404), "ability-two", 65, BOTH, 0),
    Step("choose-none", "Return", "workshop", 66, AIR_SUPERIORITY),
    Step("apply-single", (295, 500), "workshop", 66, AIR_SUPERIORITY),
    Step("leave-single", (295, 524), "map"),
    Step("open-load", "ctrl+l", "load"),
    Step("load-dialog", (425, 240), "load"),
    Step("load-summary", (445, 512), "load-summary"),
    Step("confirm-load", (356, 470), "map"),
    Step("reopen-loaded", "u", "workshop", 66, AIR_SUPERIORITY),
    Step("select-restored", (349, 728), "workshop", 65, BOTH),
    Step("finish", "Escape", "map"),
)


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [step.action for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original dual-ability Needlejet fixture or controls")


def validate_point(point, step):
    action, screen = step.action, step.screen
    kind = [item.action for item in STEPS]
    index = kind.index(action)
    modal = 0 if screen == "map" else 2 if screen in ROWS else 1
    if (point["action"], point["screen"], point["modal_state"], point["workshop_open"]) != (
        action, screen, modal, screen == "workshop" or screen in ROWS,
    ):
        raise ProtocolError(f"Original dual-ability Needlejet surface differs at {action}")
    draft = dict(DRAFT, slot=step.slot, chassis_id=5, ability_flags=step.flags) if step.slot is not None else None
    dual = DUAL_JET if index >= kind.index("apply-both") else None
    single = SINGLE_JET if kind.index("apply-single") <= index < kind.index("load-summary") else None
    saved = index >= kind.index("confirm-save")
    if (point["draft"], point["dual_design"], point["single_design"], point["save_present"]) != (draft, dual, single, saved):
        raise ProtocolError(f"Original dual-ability Needlejet draft, stored recipe, or save differs at {action}")
    records = elements_by_id(point)
    if screen in ROWS:
        options = [r for r in records.values() if r["role"] == "option"]
        costs = [r["label"] for name, r in records.items() if name.endswith("-cost")]
        if ([r["label"] for r in options], [r["row"] for r in options if r["selected"]], costs) != (
            list(ROWS[screen]), [step.selection], ["COST: 1"] * (len(options) - 1),
        ) or tuple(records[key]["label"] for key in ("title", "ok-label", "cancel-label")) != (
            "SELECT SPECIAL ABILITY", "OK", "CANCEL",
        ):
            raise ProtocolError("Original dual-ability Needlejet picker rows, labels, or focus differ")
    elif screen == "workshop":
        two = step.flags == BOTH
        expected = (
            "NEEDLEJET", "AIR", "8", "AIR SUPERIORITY:", "ATTACKS AIR UNITS", "HIGH MORALE:" if two else "NONE",
            "TRAINED GUN TACTICAL" if two else "GUN TACTICAL", "COST: 32" if two else "COST: 24",
            "<1>-1-8 SAM, TRAINED" if two else "<1>-1-8 SAM", "APPLY", "DONE", "CANCEL",
        )
        keys = ("chassis-name", "chassis-domain", "chassis-movement", "ability-1-name", "ability-1-detail",
                "ability-2-name", "preview-name", "material-quote", "design-stats", "apply-label", "done-label", "cancel-label")
        if tuple(records[key]["label"] for key in keys) != expected:
            raise ProtocolError(f"Original dual-ability Needlejet visible cards, quote, or buttons differ at {action}")
        if two and (records["ability-2-detail-1"]["label"], records["ability-2-detail-2"]["label"]) != ("GAINS", "MORALE UPGRADE"):
            raise ProtocolError("Original dual-ability Needlejet secondary ability detail differs")
        for name in ("ability-1", "ability-2", "chassis", "apply", "done", "cancel"):
            control = records[name]
            native = control["native_bounds"]
            if len(native) != 4 or any(type(n) is not int for n in native):
                raise ProtocolError("Original dual-ability Needlejet native control rectangle is incomplete")
            if control["bounds"] != (card_frame(native) if control["role"] == "card" else native):
                raise ProtocolError("Original dual-ability Needlejet native and painted control rectangles differ")
    elif screen in ("save", "load"):
        if records["caption"]["label"] != screen.upper() or tuple(records[k]["label"] for k in ("ok-label", "cancel-label")) != (
            "OK", "CANCEL",
        ):
            raise ProtocolError("Original dual-ability Needlejet file selector differs")
        if action != "save-dialog" and records["filename-ink"]["label"] != FILE_NAME:
            raise ProtocolError("Original dual-ability Needlejet file label differs")
        if screen == "load" and not records["entry-file"]["selected"]:
            raise ProtocolError("Original dual-ability Needlejet saved file lacks focus")
    elif screen == "load-summary" and tuple(records[k]["label"] for k in ("caption", "mission-year")) != (
        "DIFFICULTY LEVEL: CITIZEN", "MISSION YEAR 2101",
    ):
        raise ProtocolError("Original dual-ability Needlejet Load summary differs")
    elif screen == "map" and records:
        raise ProtocolError("Original dual-ability Needlejet map retained modal geometry")


def validate_output(output):
    worlds = output["world_snapshots"]
    if tuple(worlds) != tuple(sorted(WORLD_SNAPSHOTS)):
        raise ProtocolError("Original dual-ability Needlejet world checkpoints differ")
    world = worlds["opening-map"]
    human = [(row["id"], row["owned_tech_ids"]) for row in world["players"] if row["is_human"]]
    if world["turn"] != 1 or [r["id"] for r in world["players"]] != list(range(1, 8)) or human != [(1, TECHNOLOGIES)]:
        raise ProtocolError("Original dual-ability Needlejet lost a faction or the starting technology fixture")
    if any(value != world for value in worlds.values()) or not output["save_unchanged"]:
        raise ProtocolError("Original dual-ability Needlejet changed recorded world or private save across reload")
    if [row for row in output["initial_prototypes"] if 64 <= row["slot"] < 128] != [STOCK_JET]:
        raise ProtocolError("Original dual-ability Needlejet has unexpected initial prototypes")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original dual-ability Needlejet trace is incomplete")
    for point, step in zip(trace, STEPS, strict=True):
        validate_point(point, step)
    points = {point["action"]: point for point in trace}
    if points["reselect"]["locations"] != points["select-restored"]["locations"]:
        raise ProtocolError("Original dual-ability Needlejet control and card locations differ after reload")
