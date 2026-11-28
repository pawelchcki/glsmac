"""Original one-unit map upgrade with insufficient and sufficient treasury."""

from dataclasses import dataclass

from protocol import ProtocolError
from ui.workshop_production_contract import FIXTURE as BUILD_FIXTURE
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_individual_upgrade.v1"
NATURAL_CASE = "workshop-individual-upgrade-insufficient-energy"
FUNDED_CASE = "workshop-individual-upgrade-confirmed"
PRICE = 40
ENERGY = {"1": 14, "2": 11, "3": 13, "4": 101, "5": 11, "6": 13, "7": 13}
SOURCE_UNIT = {
    "runtime_id": 7, "owner": 1, "x": 19, "y": 67, "prototype_id": 66, "prototype_name": "Laser Infantry",
    "damage": 0, "order_code": 0, "movement_spent": 0, "work": 0, "home_base_id": 0,
}
UPGRADED_UNIT = dict(SOURCE_UNIT, prototype_id=65, prototype_name="Laser Squad", movement_spent=3)
BASE_DESIGN = {"chassis_id": 0, "reactor_id": 1, "ability_flags": 0, "obsolete_for_player": False, "prototyped": True}
DESIGNS = [
    dict(BASE_DESIGN, slot=64, name="Synthmetal Garrison", weapon_id=0, armor_id=1, stored_cost=2),
    dict(BASE_DESIGN, slot=65, name="Laser Squad", weapon_id=1, armor_id=1, stored_cost=3),
    dict(BASE_DESIGN, slot=66, name="Laser Infantry", weapon_id=1, armor_id=0, stored_cost=2),
]
NOTICE_LINES = (
    "THIS LASER INFANTRY (2-1-1) UNIT COULD BE UPGRADED TO THE LASER",
    "SQUAD (2-2-1) MODEL AT A COST OF 40 ENERGY CREDITS, BUT WE",
    "PRESENTLY HAVE ONLY 14 CREDITS IN RESERVE.",
)
QUOTE_LINES = (
    "THIS LASER INFANTRY (2-1-1) UNIT CAN BE UPGRADED TO THE LASER",
    "SQUAD (2-2-1) MODEL AT A COST OF 40 ENERGY CREDITS. (114 CREDITS",
    "AVAILABLE).",
)
CHOICES = ("NEVER MIND—TOO EXPENSIVE.", "VERY WELL, MAKE THE UPGRADE.")


@dataclass(frozen=True)
class Step:
    action: str
    control: str | tuple[int, int] | None
    screen: str
    menu: str = "closed"
    choice: int | None = None
    upgraded: bool = False


START = (
    Step("built", None, "map"),
    Step("open-menu", (60, 539), "map", "root"),
    Step("open-action", (27, 427), "map", "action"),
)
PLANS = {
    NATURAL_CASE: (*START, Step("request-upgrade", "upgrade-command", "notice", "root"),
                   Step("acknowledge", "Return", "map", "root")),
    FUNDED_CASE: (*START, Step("request-upgrade", "upgrade-command", "quote", "root", 0),
                  Step("decline", "Return", "map", "root"),
                  Step("reopen-quote", "ctrl+u", "quote", choice=0),
                  Step("highlight-confirm", "Down", "quote", choice=1),
                  Step("confirm-upgrade", "Return", "map", upgraded=True),
                  Step("inspect-spent", (245, 727), "map", upgraded=True)),
}


def bonus_for(case):
    return 100 if case["id"] == FUNDED_CASE else 0


def validate_case(case):
    if case["id"] not in PLANS or case["algorithm"] != ALGORITHM:
        raise ProtocolError("Unsupported original individual upgrade case")
    fixture = {**BUILD_FIXTURE, "additional_starting_technology": "Indust", "energy_bonus": bonus_for(case)}
    if case["input"] != {"fixture": fixture, "actions": [step.action for step in PLANS[case["id"]][1:]]}:
        raise ProtocolError("Unsupported original individual upgrade fixture or control path")


def validate_point(point, step, case):
    world = point["world"]
    human = [(p["id"], p["owned_tech_ids"]) for p in world["players"] if p["is_human"]]
    if human != [(1, [1, 3])] or [p["id"] for p in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original individual upgrade lost a faction or the starting technology fixture")
    modal = int(step.screen != "map" or step.menu == "action")
    selection = {"mode": 0, "unit_runtime_id": -1} if step.upgraded else {"mode": 1, "unit_runtime_id": 7}
    if (point["action"], world["turn"], point["modal_state"], point["map_selection"], point["workshop_open"]) != (
        step.action, 4, modal, selection, False,
    ):
        raise ProtocolError(f"Original individual upgrade mode or selection differs at {step.action}")
    actors = [u for u in world["units"] if u["runtime_id"] == 7]
    if actors != [UPGRADED_UNIT if step.upgraded else SOURCE_UNIT] or point["designs"] != DESIGNS:
        raise ProtocolError("Original individual upgrade unit identity, movement, or prototype table differs")
    energy = ENERGY["1"] + bonus_for(case) - (PRICE if step.upgraded else 0)
    city = point["human_base"]
    if (point["energy"], city["runtime_id"], city["owner"], city["x"], city["y"], city["project_id"], city["raw_minerals"],
            point["queue"]) != (dict(ENERGY, **{"1": energy}), 0, 1, 19, 67, 66, 0, {"current": 66, "waiting": []}):
        raise ProtocolError("Original individual upgrade treasury, current production, or queue differs")
    records = elements_by_id(point)
    if ("main-menu" in records) != (step.menu != "closed") or ("action-menu" in records) != (step.menu == "action"):
        raise ProtocolError("Original individual upgrade menu visibility differs")
    if step.menu == "action" and (records["upgrade-command"]["label"], records["upgrade-command"]["tone"],
                                  records["upgrade-shortcut"]["label"]) != ("UPGRADE UNIT", "light", "CTRL+U"):
        raise ProtocolError("Original individual upgrade Action command differs")
    labels = ("LASER SQUAD", "(2-2-1)", "ALREADY MOVED") if step.upgraded else ("LASER INFANTRY", "(2-1-1)", "MOVES: 1")
    if tuple(records[k]["label"] for k in ("unit", "stats", "movement")) != labels or (
        records["credits"]["label"], records["year"]["label"]
    ) != (f"ENERGY: {energy}", "MISSION YEAR 2104"):
        raise ProtocolError("Original individual upgrade painted unit, movement, or treasury differs")
    if step.screen == "map":
        if (records["map-base"]["label"], records["map-project"]["label"]) != ("GAIA'S LANDING", "LASER INFANTRY"):
            raise ProtocolError("Original individual upgrade painted city production differs")
    else:
        lines = tuple(records[f"line-{i}"]["label"] for i in range(3))
        if (records["caption"]["label"], lines, records["ok-label"]["label"]) != (
            "OPERATIONS DIRECTOR", QUOTE_LINES if step.screen == "quote" else NOTICE_LINES, "OK",
        ):
            raise ProtocolError("Original individual upgrade price or reserve notice differs")
        options = [row for row in records.values() if row["id"].startswith("choice-") and row["role"] == "option"]
        if (tuple(row["label"] for row in options), [i for i, row in enumerate(options) if row["selected"]]) != (
            CHOICES if step.screen == "quote" else (), [step.choice] if step.screen == "quote" else [],
        ):
            raise ProtocolError("Original individual upgrade paid quote choices or focus differ")


def validate_output(output, case):
    trace = output["trace"]
    plan = PLANS[case["id"]]
    if len(trace) != len(plan):
        raise ProtocolError("Original individual upgrade trace is incomplete")
    world = trace[0]["world"]
    upgraded = dict(world, units=[UPGRADED_UNIT if u["runtime_id"] == 7 else u for u in world["units"]])
    for point, step in zip(trace, plan, strict=True):
        validate_point(point, step, case)
        if point["world"] != (upgraded if step.upgraded else world):
            raise ProtocolError("Original individual upgrade changed additional observed world fields")


def validate_pair(results):
    if set(results) != set(PLANS):
        return
    natural = results[NATURAL_CASE]["trace"][0]
    funded = results[FUNDED_CASE]["trace"][0]
    for key in ("world", "designs", "queue"):
        if natural[key] != funded[key]:
            raise ProtocolError("Original individual upgrade treasury fixtures differ in additional observed fields")
