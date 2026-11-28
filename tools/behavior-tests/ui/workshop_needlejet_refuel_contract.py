"""Original Needlejet fuel and turn-confirmation checkpoints for a fixed fixture."""

from copy import deepcopy
from dataclasses import dataclass, replace

from protocol import ProtocolError
from ui import workshop_needlejet_flight_contract as flight
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_needlejet_refuel.v1"
STARTING_CASE = "workshop-trained-gun-needlejet-first-flight"
HOME_CASE = "workshop-needlejet-end-turn-at-home"
AWAY_CASE = "workshop-needlejet-end-turn-away"
HEADING = "OPERATIONS DIRECTOR"
CANCEL = "CANCEL."
CONFIRM = "YES, END THE TURN."
PROMPT = ("SOME OF OUR UNITS HAVE NOT YET MOVED THIS TURN. DO YOU REALLY WANT TO", "END THE TURN NOW?")
ACTIVE_UNIT = {"mode": 1, "unit_runtime_id": flight.BIRTH["runtime_id"]}


@dataclass(frozen=True)
class Point:
    action: str
    control: str | tuple[int, int] | None
    turn: int
    x: int
    spent: int
    moves: int
    fuel: str
    minerals: int
    choice: str | None = None
    work: int = 0


REPLAYED = Point("replay-first-flight", None, 2, 19, 6, 8, "18/20", 0)
DEPARTED = replace(REPLAYED, action="fly-east-again", control="KP_Right", x=21, spent=9, moves=7, fuel="17/20")
HOME_NEXT = Point("confirm-end-turn", "Return", 3, 19, 0, 10, "20/20", 1)
AWAY_NEXT = Point("confirm-end-turn", "Return", 2, 21, 0, 10, "10/20", 1, work=1)
NAMED_CASES = {
    HOME_CASE: {"flight_case": STARTING_CASE, "end_tile": [19, 67],
                "actions": ["replay-first-flight", "request-end-turn", "highlight-yes", "confirm-end-turn"]},
    AWAY_CASE: {"flight_case": STARTING_CASE, "end_tile": [21, 67],
                "actions": ["replay-first-flight", "fly-east-again", "request-end-turn", "highlight-yes", "confirm-end-turn"]},
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM or case["input"] != NAMED_CASES.get(case["id"]):
        raise ProtocolError("Unsupported original Needlejet refuel fixture or control path")


def plan(case):
    before, after = (DEPARTED, AWAY_NEXT) if case["id"] == AWAY_CASE else (REPLAYED, HOME_NEXT)
    departure = (DEPARTED,) if case["id"] == AWAY_CASE else ()
    return (REPLAYED, *departure,
            replace(before, action="request-end-turn", control=(890, 584), choice=CANCEL),
            replace(before, action="highlight-yes", control="Down", choice=CONFIRM),
            after)


def validate_point(point, expected):
    action = expected.action
    world = point["world"]
    locations = elements_by_id(point)
    if (point["action"], world["turn"], point["modal_state"], point["map_selection"], point["workshop_open"]) != (
        action, expected.turn, int(expected.choice is not None), ACTIVE_UNIT, False,
    ):
        raise ProtocolError(f"Original Needlejet refuel turn or selection differs at {action}")
    human = [(p["id"], p["owned_tech_ids"]) for p in world["players"] if p["is_human"]]
    if human != [(1, flight.TECHNOLOGIES)] or [p["id"] for p in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Needlejet refuel lost a faction or the declared tech fixture")
    actor = dict(flight.BIRTH, x=expected.x, movement_spent=expected.spent, work=expected.work)
    if [u for u in world["units"] if u["prototype_id"] == flight.DESIGN["slot"]] != [actor]:
        raise ProtocolError("Original Needlejet refuel identity, position, or movement differs")
    base = point["human_base"]
    if (base["runtime_id"], base["owner"], base["x"], base["y"], base["project_id"], base["raw_minerals"],
            point["queue_size"], point["design"]) != (0, 1, 19, 67, 65, expected.minerals, 0, flight.DESIGN):
        raise ProtocolError("Original Needlejet refuel base or design differs")
    at_base = expected.x == 19
    land, east = point["tile_anchors"]
    if (land["xy"], land["base_present"], land["vehicle_present"], east["xy"], east["base_present"],
            east["vehicle_present"], point["garrison"]) != (
        [19, 67], True, True, [21, 67], False, not at_base, [0, 7] if at_base else [0],
    ):
        raise ProtocolError("Original Needlejet refuel tile occupants differ")
    labels = {"unit-name-line-one": "TRAINED GUN", "unit-name-line-two": "NEEDLEJET", "home-base": "GAIA'S LANDING",
              "moves": f"MOVES: {expected.moves}", "fuel-caption": "FUEL:", "visible-fuel": expected.fuel,
              "tile-coordinates": f"({expected.x},67)", "mission-year": f"MISSION YEAR {2100 + expected.turn}",
              "turn-label": "TURN COMPLETE"}
    if any(locations[key]["label"] != value for key, value in labels.items()):
        raise ProtocolError(f"Original Needlejet refuel painted HUD differs at {action}")
    if locations["visible-fuel"]["rgb"] != ([255, 255, 0] if expected.fuel == "10/20" else [0, 255, 0]):
        raise ProtocolError("Original Needlejet refuel painted fuel color differs")
    if expected.choice:
        options = [row for row in locations.values() if row["role"] == "option"]
        prompt = tuple(locations[key]["label"] for key in ("prompt-first-line", "prompt-second-line"))
        if (prompt, [row["label"] for row in options], [row["label"] for row in options if row["selected"]],
                locations["heading"]["label"], locations["ok-label"]["label"]) != (
            PROMPT, [CANCEL, CONFIRM], [expected.choice], HEADING, "OK",
        ):
            raise ProtocolError("Original Needlejet turn confirmation labels or focus differ")
    elif "confirmation" in locations:
        raise ProtocolError("Original Needlejet refuel confirmation leaked into the map view")


def validate_output(output, case):
    points = output["trace"]
    phases = plan(case)
    if len(points) != len(phases):
        raise ProtocolError("Original Needlejet refuel trace is incomplete")
    for point, expected in zip(points, phases, strict=True):
        validate_point(point, expected)
    before, opened, highlighted, _ = points[-4:]
    if before["world"] != opened["world"] or opened["world"] != highlighted["world"]:
        raise ProtocolError("Original Needlejet turn confirmation changed the observed world before confirmation")
    if case["id"] == AWAY_CASE:
        world = deepcopy(points[0]["world"])
        index, = [i for i, row in enumerate(world["units"]) if row["runtime_id"] == flight.BIRTH["runtime_id"]]
        world["units"][index] = dict(flight.BIRTH, x=DEPARTED.x, movement_spent=DEPARTED.spent)
        if before["world"] != world:
            raise ProtocolError("Original Needlejet departure changed other observed world fields")


def validate_pair(outputs):
    if set(outputs) != set(NAMED_CASES):
        return
    home, away = (outputs[name]["trace"] for name in (HOME_CASE, AWAY_CASE))
    if home[0] != away[0]:
        raise ProtocolError("Original Needlejet refuel scenarios differ before the final departure")
    expected = deepcopy(home[-1]["world"])
    expected["turn"] = AWAY_NEXT.turn
    index, = [i for i, row in enumerate(expected["units"]) if row["runtime_id"] == flight.BIRTH["runtime_id"]]
    expected["units"][index] = dict(flight.BIRTH, x=AWAY_NEXT.x, work=AWAY_NEXT.work)
    if expected != away[-1]["world"]:
        raise ProtocolError("Original Needlejet home and away comparisons differ in other observed world fields")
