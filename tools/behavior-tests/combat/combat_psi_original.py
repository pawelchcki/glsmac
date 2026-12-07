"""Observe strategic Psi Attack and Psi Defense component scores in SMAX."""

import struct

from combat.trace_runner import run_adapter
from original import EXPANSION_ENABLED, FACTION_STRIDE
from protocol import ProtocolError, _fields


ALGORITHM = "combat.strategic_psi.v1"
WEAPON_STRATEGY = ("weap_strat", 0x0057D2E0, 0x0057D35D)
ARMOR_STRATEGY = ("arm_strat", 0x0057D270, 0x0057D2D5)
PSI_FACTOR = ("psi_factor", 0x00501500, 0x005015AB)
FUNCTIONS = (WEAPON_STRATEGY, ARMOR_STRATEGY, PSI_FACTOR)

PSI_WEAPON_ID = 15
PSI_ARMOR_ID = 9
WEAPON_OFFENSE = 0x0094AE68
ARMOR_DEFENSE = 0x0094F280
LAND_PSI_OFFENSE = 0x0094979C
LAND_PSI_DEFENSE = 0x009497A8
ENEMY_BEST_WEAPON = 0x0096D20C
FACTION_PSI = 0x00946F4C
FACTION_RULE_STRIDE = 0x59C
BASE_OWNER = 0x0097D044
BASE_STRIDE = 308
# Distinct synthetic host base IDs for the two project records.
PROJECTS = (("dream_twister_owner", 0x009A6560, 0),
            ("neural_amplifier_owner", 0x009A6538, 3))

BOUNDS = {
    "faction": (1, 7),
    "faction_psi_percent": (-100, 100),
    "enemy_best_weapon": (0, 99),
    "enemy_best_armor": (0, 99),
    "land_psi_offense": (1, 8),
    "land_psi_defense": (1, 8),
}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported strategic psi contract")
    values = case["input"]
    _fields(values, [*BOUNDS, *(key for key, _, _ in PROJECTS)])
    for name, (low, high) in BOUNDS.items():
        value = values[name]
        if type(value) is not int or not low <= value <= high:
            raise ProtocolError(f"{name} must be an integer in {low}..{high}")
    for key, _, _ in PROJECTS:
        owner = values[key]
        if owner is not None and (type(owner) is not int or not 1 <= owner <= 7):
            raise ProtocolError(f"{key} must be null or a faction slot in 1..7")
    return values


def observe(oracle, values):
    faction = values["faction"]
    fixture = [
        (EXPANSION_ENABLED, struct.pack("<i", 1)),
        (WEAPON_OFFENSE + 16 * PSI_WEAPON_ID, struct.pack("<b", -1)),
        (ARMOR_DEFENSE + 16 * PSI_ARMOR_ID, struct.pack("<b", -1)),
        (LAND_PSI_OFFENSE, struct.pack("<i", values["land_psi_offense"])),
        (LAND_PSI_DEFENSE, struct.pack("<i", values["land_psi_defense"])),
        (ENEMY_BEST_WEAPON + FACTION_STRIDE * faction,
         struct.pack("<ii", values["enemy_best_weapon"], values["enemy_best_armor"])),
        (FACTION_PSI + FACTION_RULE_STRIDE * faction, struct.pack("<i", values["faction_psi_percent"])),
    ]
    for key, project, base_id in PROJECTS:
        owner = values[key]
        fixture.append((project, struct.pack("<i", -1 if owner is None else base_id)))
        if owner is not None:
            fixture.append((BASE_OWNER + BASE_STRIDE * base_id, bytes([owner])))

    return {
        label: oracle.execute(ALGORITHM, (component_id, faction), fixture, function=function,
                              dependencies=(PSI_FACTOR[1:],))
        for label, component_id, function in (
            ("weapon_score", PSI_WEAPON_ID, WEAPON_STRATEGY),
            ("armor_score", PSI_ARMOR_ID, ARMOR_STRATEGY),
        )
    }


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
