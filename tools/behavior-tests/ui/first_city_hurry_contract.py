"""Original first-city Hurry quote and paid partial-purchase contract."""

from copy import deepcopy

from protocol import ProtocolError
from ui.workshop_component_locations_contract import FIXTURE as STOCK, SIZE
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.first_city_hurry.v1"
FIXTURE = {**STOCK, "viewport": SIZE, "energy_input": "stock", "payment": 10}
BASELINE_ENERGY = {str(i): energy for i, energy in enumerate((11, 10, 10, 110, 10, 10, 10), 1)}
PAID_ENERGY = {**BASELINE_ENERGY, "1": 1}
CHOICES = ("NEVER MIND.", "MAKE PARTIAL PAYMENT.")
STEPS = (
    ("initial", None, "map", 0),
    ("open-base", "Return", "base", 0),
    ("open-hurry", (189, 743), "quote", 1),
    ("cancel-hurry", "Return", "base", 0),
    ("reopen-hurry", (189, 743), "quote", 1),
    ("highlight-partial", "Down", "quote", 1),
    ("open-payment", "Return", "payment", 1),
    ("type-payment", "type", "payment", 1),
    ("confirm-payment", (360, 419), "base", 0),
    ("close-base", "Escape", "map", 0),
)
PAID_STEPS = {"confirm-payment", "close-base"}


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [step[0] for step in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original first-city Hurry fixture or inputs")


def validate_point(point, step):
    action, _, screen, modal = step
    if (point["action"], point["screen"], point["modal_state"]) != (action, screen, modal):
        raise ProtocolError(f"Original Hurry did not observe {action}")
    paid = action in PAID_STEPS
    if point["energy"] != (PAID_ENERGY if paid else BASELINE_ENERGY):
        raise ProtocolError("Original Hurry energy balances differ")
    if (point["project_id"], point["raw_minerals"]) != (1, 11 if paid else 9):
        raise ProtocolError("Original Hurry project or native mineral stock differs")
    records = elements_by_id(point)
    render = point["render"]
    if screen == "quote":
        options = [row for row in records.values() if row["role"] == "option"]
        if [row["label"] for row in options] != list(CHOICES):
            raise ProtocolError("Original Hurry quote did not show its stock choices")
        selected, = [i for i, row in enumerate(options) if row["selected"]]
        if selected != int(action == "highlight-partial") or render["selected"] != selected:
            raise ProtocolError("Original Hurry quote did not show its edge of selection")
        if (render["full_cost_energy"], render["available_energy"]) != (32, point["energy"]["1"]):
            raise ProtocolError("Original Hurry quote cost or reserve differs")
    elif screen == "payment":
        edited = action == "type-payment"
        if (render["minimum"], render["maximum"], render["value"]) != (0, 11, 10 if edited else 11):
            raise ProtocolError("Original Hurry payment range or value differs")
        if ("input-selection" in records) == edited:
            raise ProtocolError("Original Hurry draft payment focus differs")
    elif screen == "base":
        if (render["base_name"], render["production"], render["turns"], render["credits"]) != (
            "GAIA'S LANDING", "FORMERS", 5 if paid else 7, point["energy"]["1"],
        ):
            raise ProtocolError("Original Hurry base paint does not match the transaction")
    elif records or render is not None:
        raise ProtocolError("Original Hurry dialog or base is still painted on the map")


def validate_output(output):
    before = output["initial_world"]
    if before["turn"] != 1 or [row["id"] for row in before["players"]] != list(range(1, 8)):
        raise ProtocolError("Original Hurry requires the declared first-city world")
    expected = deepcopy(before)
    city, = [row for row in expected["bases"] if row["owner"] == 1]
    city["raw_minerals"] = 11
    if output["paid_world"] != expected:
        raise ProtocolError("Original Hurry altered other observed world fields")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original Hurry trace is incomplete")
    for point, step in zip(trace, STEPS, strict=True):
        validate_point(point, step)
    points = {point["action"]: point for point in trace}
    if points["open-hurry"]["locations"] != points["reopen-hurry"]["locations"]:
        raise ProtocolError("Original Hurry quote did not reopen on its original default")
