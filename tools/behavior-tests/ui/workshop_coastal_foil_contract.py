"""Original coastal Workshop Chassis choice and new armored Transport design."""

from protocol import ProtocolError
from ui.workshop_component_locations_contract import DRAFT, FIXTURE as STOCK, SIZE
from ui.workshop_special_locations_contract import elements_by_id


ALGORITHM = "ui.workshop_coastal_foil.v1"
FIXTURE = {**STOCK, "terrain": "flat-arid-with-shallow-coast", "viewport": SIZE,
           "shallow_patch": {"bounds": [20, 63, 27, 72], "contour": 50},
           "added_starting_technologies": ["DocFlex", "Indust"]}
TECHNOLOGIES = [1, 6, 36]
SHIP = {"slot": 68, "name": "Transport", "chassis_id": 3, "weapon_id": 19, "armor_id": 1, "reactor_id": 1,
        "ability_flags": 0, "stored_cost": 4, "obsolete_for_player": False, "prototyped": True}
COAST = {"base_id": 0, "land_tile": {"xy": [19, 67], "contour": 64, "region": 1},
         "adjacent_shallows": [{"xy": xy, "contour": 50, "region": 65} for xy in ([20, 66], [20, 68], [21, 67])],
         "shallow_tile_count": 31}
MODALS = {"map": 0, "workshop": 1, "chassis": 2, "weapon": 2, "armor": 2}
GRIDS = {"chassis": (5, 4), "weapon": (5, 5, 5, 5), "armor": (5, 5, 4)}
LABELS = {
    "chassis": {(0, 0): "INFANTRY", (0, 3): "FOIL"},
    "weapon": {(0, 0): "HAND WEAPONS", (3, 2): "COLONY MODULE", (3, 3): "TERRAFORMING UNIT", (3, 4): "TROOP TRANSPORT"},
    "armor": {(0, 0): "NO ARMOR", (0, 1): "SYNTHMETAL ARMOR"},
}
# Native draft values are (slot, chassis, weapon, armor).
SEA_COLONY = (68, 3, 17, 0)
LAND_COLONY = (68, 0, 17, 0)
BARE_TRANSPORT = (68, 3, 19, 0)
ARMORED_TRANSPORT = (68, 3, 19, 1)
STEPS = (
    ("initial", None, "map", None),
    ("open-workshop", "u", "workshop", SEA_COLONY),
    ("open-chassis", (295, 215), "chassis", SEA_COLONY),
    ("choose-infantry", (295, 219), "workshop", LAND_COLONY),
    ("reopen-on-infantry", (295, 215), "chassis", LAND_COLONY),
    ("hover-foil", ("move", 617, 219), "chassis", LAND_COLONY),
    ("cancel-hover", "Escape", "workshop", LAND_COLONY),
    ("reopen-before-foil", (295, 215), "chassis", LAND_COLONY),
    ("choose-foil", (617, 219), "workshop", SEA_COLONY),
    ("reopen-on-foil", (295, 215), "chassis", SEA_COLONY),
    ("click-unlabelled", (727, 219), "workshop", SEA_COLONY),
    ("open-weapon", (295, 305), "weapon", SEA_COLONY),
    ("choose-transport", (724, 501), "workshop", BARE_TRANSPORT),
    ("open-armor", (295, 401), "armor", BARE_TRANSPORT),
    ("choose-synthmetal", (402, 219), "workshop", ARMORED_TRANSPORT),
    ("apply-design", (295, 500), "workshop", ARMORED_TRANSPORT),
    ("leave", (295, 524), "map", None),
    ("reopen-workshop", "u", "workshop", (69, 3, 17, 0)),
    ("reselect-design", (349, 728), "workshop", ARMORED_TRANSPORT),
    ("close", "Escape", "map", None),
)


def validate_case(case):
    expected = {"fixture": FIXTURE, "actions": [row[0] for row in STEPS[1:]]}
    if case["algorithm"] != ALGORITHM or case["input"] != expected:
        raise ProtocolError("Unsupported original coastal Workshop fixture")


def validate_point(point, step, committed):
    action, _, screen, draft = step
    fields = ("slot", "chassis_id", "weapon_id", "armor_id")
    native = dict(DRAFT, **dict(zip(fields, draft, strict=True))) if draft is not None else None
    if (point["action"], point["screen"], point["modal_state"], point["draft"], point["design"]) != (
        action, screen, MODALS[screen], native, SHIP if committed else None,
    ):
        raise ProtocolError(f"Original coastal Workshop native checkpoint differs at {action}")
    records = elements_by_id(point)
    if screen in GRIDS:
        options = [row for row in records.values() if row["role"] == "option"]
        expected = [(row, col, LABELS[screen].get((row, col)))
                    for row, width in enumerate(GRIDS[screen]) for col in range(width)]
        if [(row["row"], row["column"], row["label"]) for row in options] != expected:
            raise ProtocolError(f"Original coastal Workshop {screen} choices do not match")
        selected = (0, draft[1]) if screen == "chassis" else (3, 2) if screen == "weapon" else (0, 0)
        highlighted = (0, 3) if action == "hover-foil" else selected
        for field, expected in (("selected", selected), ("highlighted", highlighted)):
            if [(row["row"], row["column"]) for row in options if row[field]] != [expected]:
                raise ProtocolError(f"Original coastal Workshop {field} state differs")
        if screen == "chassis" and (records["cell-0-3-category"]["label"], records["cell-0-3-value"]["label"]) != ("SEA", "4"):
            raise ProtocolError("Original Foil movement metric differs")
    elif screen == "workshop":
        chassis, weapon, armor = draft[1:]
        expected = (56 if chassis == 3 else 24) if weapon == 17 else (32 if armor else 24)
        if point["render"]["cost_minerals"] != expected:
            raise ProtocolError("Original coastal Workshop material quote differs")
        name = "FOIL" if chassis == 3 else "INFANTRY"
        if records["chassis-name"]["label"] != name or records["armor-metric"]["label"] != f"LEVEL {armor + 1}":
            raise ProtocolError("Original coastal Workshop card display differs")
    elif records or point["render"] is not None:
        raise ProtocolError("Original Workshop surface remains visible on the map")


def validate_output(output):
    world = output["world"]
    if world["turn"] != 1 or [row["id"] for row in world["players"]] != list(range(1, 8)):
        raise ProtocolError("Original coastal Workshop requires all seven starting factions")
    human = [row for row in world["players"] if row["is_human"]]
    if [(row["id"], row["owned_tech_ids"]) for row in human] != [(1, TECHNOLOGIES)] or output["coast"] != COAST:
        raise ProtocolError("Original coastal Workshop source or native shore check differs")
    trace = output["trace"]
    if len(trace) != len(STEPS):
        raise ProtocolError("Original coastal Workshop trace is incomplete")
    committed = False
    for step, point in zip(STEPS, trace, strict=True):
        committed = committed or step[0] == "apply-design"
        validate_point(point, step, committed)
    locations = {point["action"]: point["locations"] for point in trace}
    for first, second in (("open-chassis", "reopen-on-foil"), ("reopen-on-infantry", "reopen-before-foil"),
                          ("choose-foil", "click-unlabelled"), ("apply-design", "reselect-design")):
        if locations[first] != locations[second]:
            raise ProtocolError(f"Original coastal Workshop locations differ between {first} and {second}")
