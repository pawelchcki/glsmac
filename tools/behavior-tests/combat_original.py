#!/usr/bin/env python3
"""Observe the original basic conventional combat strength helpers."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

from original import FACTION_STRIDE, OriginalOracle, ProbeError, load_image
from protocol import ProtocolError, _fields, load_request, write_response


ALGORITHM = "combat.basic_strengths.v1"
FUNCTIONS = {
    "offense": ("get_basic_offense", 0x005015B0, 0x00501940),
    "defense": ("get_basic_defense", 0x00501940, 0x00501D26),
}
DEPENDENCIES = {
    "base_at": (0x004E3A50, 0x004E3B7F),
    "has_abil": (0x005BF1F0, 0x005BF310),
    "morale_veh": (0x005C0E40, 0x005C1143),
    "offense_proto": (0x005C1150, 0x005C128F),
    "armor_proto": (0x005C1290, 0x005C13AD),
}
VEHICLES = 0x00952828
PROTOTYPES = 0x009AB868
WEAPON_OFFENSE = 0x0094AE68
ARMOR_DEFENSE = 0x0094F280
INFANTRY_CHASSIS_MISSILE = 0x0094A37D
FACTION_RULE_STRIDE = 0x59C
FACTION_RULE_MORALE = 0x00946F28
FACTION_RULE_FLAGS = 0x00946F58
SOCIAL_MORALE = 0x0096CC68
COMBAT_MORALE = 0x00912420
MAP_DIMENSIONS = 0x00949870
MAP_HALF_WIDTH = 0x0068FAF0
MAP_POINTER = 0x0094A30C
MAP_FIXTURE = 0x009F0000
RECORD_SIZE = 52
ABILITIES = {"soporific_gas": 0x01000000, "dissociative_wave": 0x02000000}
FIELDS = {
    "owner": (1, 7),
    "weapon_offense": (1, 12),
    "armor_defense": (1, 12),
    "unit_morale": (0, 6),
    "social_morale": (-4, 4),
    "faction_morale": (-3, 3),
    "damage": (0, 9),
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported original combat strength contract")
    data = case["input"]
    _fields(data, {"units"})
    units = data["units"]
    if not isinstance(units, list) or len(units) != 2:
        raise ProtocolError("expected two conventional combatants")
    for unit in units:
        _fields(unit, {*FIELDS, "abilities"})
        for field, (lower, upper) in FIELDS.items():
            value = unit[field]
            if type(value) is not int or not lower <= value <= upper:
                raise ProtocolError(f"{field} must be an integer in {lower}..{upper}")
        abilities = unit["abilities"]
        if (not isinstance(abilities, list)
                or any(not isinstance(name, str) or name not in ABILITIES for name in abilities)
                or len(abilities) != len(set(abilities))):
            raise ProtocolError("expected unique supported abilities")
    if units[0]["owner"] == units[1]["owner"]:
        raise ProtocolError("combatants must have different owners")
    return units


def fixture(units):
    """Initialize only the declared vehicles, tile fields and table slices."""
    # Every tile has stock lowland altitude, no improvements or bases.
    tile = bytes((96, 64, 15, 1, 255, 0, 0, 255)) + bytes(36)
    tiles = bytearray(tile * 8)
    for index, unit in enumerate(units):
        offset = index * len(tile)
        tiles[offset + 2] = unit["owner"]
        struct.pack_into("<I", tiles, offset + 8, 2)  # vehicle present
    controls = [
        (MAP_DIMENSIONS, struct.pack("<ii", 4, 4)),
        (MAP_HALF_WIDTH, struct.pack("<i", 2)),
        (MAP_POINTER, struct.pack("<I", MAP_FIXTURE)),
        (MAP_FIXTURE, bytes(tiles)),
        (INFANTRY_CHASSIS_MISSILE, bytes(1)),
    ]
    units_by_owner = {unit["owner"]: unit for unit in units}
    for owner in range(1, 8):
        unit = units_by_owner.get(owner, {})
        controls.extend((
            (SOCIAL_MORALE + owner * FACTION_STRIDE, struct.pack("<i", unit.get("social_morale", 0))),
            (FACTION_RULE_MORALE + owner * FACTION_RULE_STRIDE, struct.pack("<i", unit.get("faction_morale", 0))),
            (FACTION_RULE_FLAGS + owner * FACTION_RULE_STRIDE, bytes(4)),
        ))
    for index, unit in enumerate(units):
        prototype_id = index + 2
        vehicle = bytearray(RECORD_SIZE)
        struct.pack_into("<hh", vehicle, 0, index * 2, 0)
        struct.pack_into("<h", vehicle, 10, prototype_id)
        vehicle[14] = unit["owner"]
        vehicle[16] = unit["damage"]
        vehicle[36] = unit["unit_morale"]
        struct.pack_into("<hhh", vehicle, 46, -1, -1, -1)

        prototype = bytearray(RECORD_SIZE)
        struct.pack_into("<I", prototype, 32, sum(ABILITIES[name] for name in unit["abilities"]))
        prototype[36:40] = bytes((0, index, index, 1))  # infantry, weapon, armor, reactor
        prototype[42] = 1  # conventional combat plan
        controls.extend((
            (VEHICLES + RECORD_SIZE * index, bytes(vehicle)),
            (PROTOTYPES + RECORD_SIZE * prototype_id, bytes(prototype)),
            (WEAPON_OFFENSE + 16 * index, bytes((unit["weapon_offense"], 0, 0))),
            (ARMOR_DEFENSE + 16 * index, bytes((unit["armor_defense"],))),
        ))
    return tuple(controls)


def observe(oracle, units):
    controls = fixture(units)
    morale = struct.pack("<ii", -1, -1)
    checkpoints = []
    for attacker, defender in ((0, 1), (1, 0)):
        for mode, actor, other, scratch_slot in (
            ("offense", attacker, defender, 0),
            ("defense", defender, attacker, 1),
        ):
            arguments = (actor, other, 0, 0)
            if mode == "offense":
                arguments += (0,)
            mutable = COMBAT_MORALE + scratch_slot * 4
            result, (morale,) = oracle.execute(
                ALGORITHM, arguments, controls + ((COMBAT_MORALE, morale),),
                function=FUNCTIONS[mode], dependencies=DEPENDENCIES.values(),
                mutable=((mutable, mutable + 4),),
                readback=((COMBAT_MORALE, COMBAT_MORALE + 8),),
                allow_argument_writes=True,
            )
            checkpoints.append({
                "kind": mode, "actor": actor, "other": other, "strength": result,
                "morale_output": list(struct.unpack("<ii", morale)),
            })
    return {"checkpoints": checkpoints}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    args = parser.parse_args()
    cases = load_request()["cases"]
    inputs = [validate_case(case) for case in cases]
    source = Path(__file__)
    oracle = OriginalOracle(load_image(args.exe))
    metadata = oracle.metadata()
    del metadata["function"], metadata["address"]
    metadata.update(
        contract=ALGORITHM,
        adapter_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        oracle_sha256=hashlib.sha256(source.with_name("original.py").read_bytes()).hexdigest(),
        functions=[{"name": name, "entry": f"0x{start:08X}", "end": f"0x{end:08X}"}
                   for name, start, end in FUNCTIONS.values()],
        observation="Basic conventional offense and defense return integers and native morale output slots",
    )
    write_response(metadata, [
        {"id": case["id"], "status": "ok", "output": observe(oracle, units)}
        for case, units in zip(cases, inputs, strict=True)
    ])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProbeError, ProtocolError) as error:
        print(f"original combat strength adapter: {error}", file=sys.stderr)
        sys.exit(1)
