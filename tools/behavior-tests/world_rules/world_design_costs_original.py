"""Observe ability-adjusted prototype rows and unit upgrade quotes in GOG SMAX."""

import struct
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from original import IMAGE_BASE, PROTOTYPE_BASE_COST, OriginalOracle, _integer, validate_input
from protocol import ProtocolError, _fields
from world_rules.trace_runner import run


PROTOTYPE = "unit.prototype_ability_cost.v1"
UPGRADE = "unit.upgrade_energy_quote.v1"
FUNCTIONS = {PROTOTYPE: ("proto_cost", 0x005A5A60, 0x005A5CE1),
             UPGRADE: ("upgrade_cost", 0x004EFD50, 0x004EFE7F)}
ABILITY_TABLE = 0x009AB538
ABILITY_STRIDE = 28
COST_SWITCH_TABLE = 0x005A5CE4
COST_SWITCH_SIZE = 7 * 4
DESIGNS = 0x009AB868
DESIGN_STRIDE = 52
NANO_FACTORY_BASE = 0x009A656C
BASE_OWNER = 0x0097D044
BASE_STRIDE = 308


def validate_case(case):
    data = case["input"]
    if case["algorithm"] == PROTOTYPE:
        _fields(data, {"components", "abilities"})
        validate_input(PROTOTYPE_BASE_COST, data["components"])
        abilities = data["abilities"]
        if not isinstance(abilities, list) or not 1 <= len(abilities) <= 2:
            raise ProtocolError("expected one or two ability records")
        previous = -1
        for ability in abilities:
            _fields(ability, {"slot", "cost_code", "land_surcharge"})
            _integer(ability["slot"], 0, 28, "ability slot")
            if ability["slot"] <= previous:
                raise ProtocolError("ability slots must be distinct and ascending")
            previous = ability["slot"]
            _integer(ability["cost_code"], -7, 8, "ability cost code")
            if type(ability["land_surcharge"]) is not bool:
                raise ProtocolError("land_surcharge must be boolean")
    elif case["algorithm"] == UPGRADE:
        _fields(data, {"faction_id", "source", "target", "nano_factory"})
        _integer(data["faction_id"], 1, 7, "faction")
        for role in ("source", "target"):
            design = data[role]
            fields = {"design_id", "chassis_speed", "weapon_cost", "armor_cost"}
            _fields(design, fields if role == "source" else fields | {"stored_rows", "prototyped"})
            _integer(design["design_id"], 0, 511, "design slot")
            for key in ("chassis_speed", "weapon_cost", "armor_cost"):
                _integer(design[key], 1, 32, key)
        if data["source"]["design_id"] == data["target"]["design_id"]:
            raise ProtocolError("upgrade designs must occupy distinct slots")
        _integer(data["target"]["stored_rows"], 0, 255, "target cost byte")
        if type(data["target"]["prototyped"]) is not bool:
            raise ProtocolError("prototyped must be boolean")
        if data["nano_factory"] is not None:
            _fields(data["nano_factory"], {"base_id", "owner"})
            _integer(data["nano_factory"]["base_id"], 0, 7, "project base")
            _integer(data["nano_factory"]["owner"], 1, 7, "project owner")
    else:
        raise ProtocolError("unsupported design cost algorithm")


def prototype_rows(oracle, data):
    components = data["components"]
    fixture = list(OriginalOracle.prototype_fixture(components))
    offset = COST_SWITCH_TABLE - IMAGE_BASE
    # The original reads these seven dispatch entries from its own verified image.
    fixture.append((COST_SWITCH_TABLE, oracle.image[offset:offset + COST_SWITCH_SIZE]))
    mask = 0
    for ability in data["abilities"]:
        mask |= 1 << ability["slot"]
        address = ABILITY_TABLE + ability["slot"] * ABILITY_STRIDE
        fixture.extend(((address + 12, struct.pack("<i", ability["cost_code"])),
                        (address + 20, struct.pack("<I", 0x400 if ability["land_surcharge"] else 0))))
    args = (components["chassis_id"], components["weapon_id"], components["armor_id"],
            mask, components["reactor"])
    return {"rows": oracle.execute(PROTOTYPE, args, fixture, function=FUNCTIONS[PROTOTYPE],
                                   allow_argument_writes=True)}


def upgrade_energy(oracle, data):
    fixture = []
    for role, chassis_id, weapon_id, armor_id in (("source", 0, 0, 0), ("target", 8, 25, 13)):
        design = data[role]
        address = DESIGNS + DESIGN_STRIDE * design["design_id"]
        fixture.extend(((address + 36, bytes((chassis_id, weapon_id, armor_id))),
                        (0x0094A378 + 144 * chassis_id, bytes((design["chassis_speed"],))),
                        (0x0094AE6B + 16 * weapon_id, bytes((design["weapon_cost"],))),
                        (0x0094F282 + 16 * armor_id, bytes((design["armor_cost"],)))))
        if role == "target":
            fixture.extend(((address + 41, bytes((design["stored_rows"],))),
                            (address + 48, bytes((4 if design["prototyped"] else 0,)))))
    project = data["nano_factory"]
    base_id = -1 if project is None else project["base_id"]
    fixture.append((NANO_FACTORY_BASE, struct.pack("<i", base_id)))
    if project is not None:
        fixture.append((BASE_OWNER + BASE_STRIDE * base_id, bytes((project["owner"],))))
    args = (data["faction_id"], data["target"]["design_id"], data["source"]["design_id"])
    tens = oracle.execute(UPGRADE, args, fixture, function=FUNCTIONS[UPGRADE],
                          allow_argument_writes=True)
    return {"energy_credits": 10 * tens}


def observe(oracle, case):
    if case["algorithm"] == PROTOTYPE:
        return prototype_rows(oracle, case["input"])
    return upgrade_energy(oracle, case["input"])


if __name__ == "__main__":
    raise SystemExit(run(__file__, FUNCTIONS, validate_case, observe))
