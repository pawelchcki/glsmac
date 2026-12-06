"""Observe original SMAX base training and native lifecycle modifiers."""

import struct

from combat.trace_runner import run_adapter
from original import FACTION_STRIDE, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "combat.base_morale_modifiers.v1"
MORALE = ("morale_mod", 0x004E6400, 0x004E65B1)
BREED = ("breed_mod", 0x004E65C0, 0x004E673D)
WORM = ("worm_mod", 0x004E6740, 0x004E68AB)
FACILITY_QUERY = ("has_fac", 0x00421670, 0x004216E9)
FACILITY_BIT = ("facility bitfield", 0x0050BA00, 0x0050BA27)
FUNCTIONS = (MORALE, BREED, WORM, FACILITY_QUERY, FACILITY_BIT)

BASE_TABLE = 0x0097D040
BASE_STRIDE = 308
FACILITY_OFFSET = 140
PENDING_SOCIAL_MORALE = 0x0096CC3C
FACTION_RULE_PSI = 0x00946F4C
FACTION_RULE_STRIDE = 0x59C
FACILITIES = {
    "childrens_creche": 2, "biology_lab": 9, "command_center": 27, "naval_yard": 28,
    "aerospace_complex": 29, "bioenhancement_center": 30, "centauri_preserve": 31,
    "temple_of_planet": 32, "brood_pit": 35,
}
PROJECT_SLOTS = {
    "command_nexus": 0x009A6518, "maritime_control_center": 0x009A653C,
    "cloudbase_academy": 0x009A65A0, "cyborg_factory": 0x009A6558,
    "xenoempathy_dome": 0x009A6534, "pholus_mutagen": 0x009A6554,
    "voice_of_planet": 0x009A6590, "dream_twister": 0x009A6560,
    "neural_amplifier": 0x009A6538,
}
HOST_BASES = {"own": 3, "rival": 4}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported base morale contract")
    values = case["input"]
    _fields(values, {"base_slot", "faction_id", "pending_morale", "faction_psi", "facilities", "projects"})
    for key, low, high in (("base_slot", 0, 2), ("faction_id", 1, 7),
                           ("pending_morale", -4, 4), ("faction_psi", -50, 50)):
        _integer(values[key], low, high, key)
    facilities = values["facilities"]
    if (not isinstance(facilities, list)
            or any(not isinstance(item, str) or item not in FACILITIES for item in facilities)
            or len(facilities) != len(set(facilities))):
        raise ProtocolError("expected unique supported local facilities")
    projects = values["projects"]
    if (not isinstance(projects, dict) or projects.keys() - PROJECT_SLOTS.keys()
            or any(not isinstance(host, str) or host not in HOST_BASES for host in projects.values())):
        raise ProtocolError("expected supported projects with own or rival hosts")
    return values


def fixture(values):
    owner = values["faction_id"]
    base = BASE_TABLE + values["base_slot"] * BASE_STRIDE
    facility_bits = bytearray(16)
    for name in values["facilities"]:
        field = FACILITIES[name]
        facility_bits[field // 8] |= 1 << (field % 8)
    controls = [
        (base + 4, bytes([owner])),
        (base + FACILITY_OFFSET, bytes(facility_bits)),
        (BASE_TABLE + HOST_BASES["own"] * BASE_STRIDE + 4, bytes([owner])),
        (BASE_TABLE + HOST_BASES["rival"] * BASE_STRIDE + 4, bytes([owner % 7 + 1])),
        (PENDING_SOCIAL_MORALE + owner * FACTION_STRIDE, struct.pack("<i", values["pending_morale"])),
        (FACTION_RULE_PSI + owner * FACTION_RULE_STRIDE, struct.pack("<i", values["faction_psi"])),
    ]
    for name, address in PROJECT_SLOTS.items():
        host = values["projects"].get(name)
        controls.append((address, struct.pack("<i", HOST_BASES[host] if host else -1)))
    return tuple(controls)


def observe(oracle, values):
    controls = fixture(values)
    arguments = (values["base_slot"], values["faction_id"])
    facility_bit = FACILITY_BIT[1:]
    training = {
        label: oracle.execute(ALGORITHM, arguments + (triad,), controls, function=MORALE,
                              dependencies=(facility_bit,), allow_argument_writes=True)
        for triad, label in enumerate(("land", "sea", "air"))
    }
    return {
        "conventional": training,
        "breeding_modifier": oracle.execute(ALGORITHM, arguments, controls, function=BREED,
                                           dependencies=(facility_bit,), allow_argument_writes=True),
        "native_lifecycle_modifier": oracle.execute(ALGORITHM, arguments, controls, function=WORM,
                                                   dependencies=(FACILITY_QUERY[1:], facility_bit)),
    }


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
