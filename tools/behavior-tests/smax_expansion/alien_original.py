"""Observe Progenitor subspace-generator counts and Council convening rights."""

import struct

from combat.trace_runner import run_adapter
from original import FACTION_STRIDE, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "smax.progenitor_generators_and_council.v1"
GENERATORS = ("generators", 0x005247B0, 0x00524862)
FACILITY_BIT = ("facility bit index and mask", 0x0050BA00, 0x0050BA27)
CAN_CALL = ("can_call_council", 0x0052C670, 0x0052C87D)
SLOTS = range(1, 8)
RULE_FLAGS = 0x00946F58
RULE_STRIDE = 0x59C
BASES = 0x0097D040
BASE_STRIDE = 308
COUNTER = 0x009F0000  # isolated synthetic caller-owned output cell


def slot_mask(value, name):
    _integer(value, 0, 254, name)
    if value & 1:
        raise ProtocolError(f"{name} must address only slots 1 through 7")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported Progenitor contract")
    values = case["input"]
    operation = values.get("operation")
    if operation == "generators":
        _fields(values, {"operation", "alien_mask", "minimum_population", "bases"})
        _integer(values["minimum_population"], 1, 999, "minimum_population")
        bases = values["bases"]
        if not isinstance(bases, list) or len(bases) > 24:
            raise ProtocolError("expected an ordered list of up to 24 bases")
        for base in bases:
            if not isinstance(base, list) or len(base) != 3:
                raise ProtocolError("expected [owner, population, facility_bits] for each base")
            _integer(base[0], 1, 7, "owner")
            _integer(base[1], 1, 127, "population")
            _integer(base[2], 0, 7, "three facility bits")
    elif operation == "convene":
        _fields(values, {"operation", "alien_mask", "living_mask", "human_mask",
                         "current_player", "guild_owner", "disable_council", "editor",
                         "omniscient", "sunspot_turns", "pbem", "session_pending",
                         "multiplayer", "commlink_masks", "alternate_contact_masks"})
        for key in ("human_mask", "living_mask"):
            slot_mask(values[key], key)
        for key in ("commlink_masks", "alternate_contact_masks"):
            masks = values[key]
            if not isinstance(masks, list) or len(masks) != len(SLOTS):
                raise ProtocolError(f"{key} must list a directed contact mask for each slot")
            for owner, mask in zip(SLOTS, masks):
                slot_mask(mask, key)
                if mask & (1 << owner):
                    raise ProtocolError(f"{key} contains self contact")
        _integer(values["current_player"], 1, 7, "current_player")
        _integer(values["guild_owner"], 0, 7, "guild_owner")
        _integer(values["sunspot_turns"], 0, 99, "sunspot_turns")
        for key in ("disable_council", "editor", "omniscient", "pbem", "session_pending", "multiplayer"):
            if type(values[key]) is not bool:
                raise ProtocolError(f"{key} must be a boolean")
    else:
        raise ProtocolError("unknown Progenitor operation")
    slot_mask(values["alien_mask"], "alien_mask")
    return values


def rule_fixture(values):
    return [(RULE_FLAGS + slot * RULE_STRIDE, bytes([0x80 if values["alien_mask"] & (1 << slot) else 0]))
            for slot in SLOTS]


def census(oracle, values):
    bases = values["bases"]
    fixture = rule_fixture(values) + [
        (0x009A64CC, struct.pack("<i", len(bases))),
        (0x00949864, struct.pack("<i", values["minimum_population"])),
    ]
    for index, (owner, population, bits) in enumerate(bases):
        record = bytearray(BASE_STRIDE)
        record[4], record[6] = owner, population
        for bit, facility in enumerate((39, 40, 41)):
            if bits & (1 << bit):
                record[140 + facility // 8] |= 1 << (facility % 8)
        fixture.append((BASES + index * BASE_STRIDE, bytes(record)))

    output_cell = ((COUNTER, COUNTER + 4),)
    counted_fixture = fixture + [(COUNTER, struct.pack("<i", -123))]
    rows = []
    for slot in SLOTS:
        options = dict(function=GENERATORS, dependencies=(FACILITY_BIT[1:],),
                       allow_argument_writes=True, instruction_limit=5000)
        active, (undersized,) = oracle.execute(
            ALGORITHM, (slot, COUNTER), counted_fixture, mutable=output_cell, readback=output_cell, **options)
        active_without_counter = oracle.execute(ALGORITHM, (slot, 0), fixture, **options)
        rows.append({"faction": slot, "active": active, "undersized": struct.unpack("<i", undersized)[0],
                     "active_without_counter": active_without_counter})
    return {"factions": rows}


def convening(oracle, values):
    guild_owner = values["guild_owner"]
    fixture = rule_fixture(values) + [
        (0x009A681C, bytes([4 * values["disable_council"]])),
        (0x009A64C0, bytes([0x40 * values["editor"] | 0x80 * values["omniscient"]])),
        (0x009A6800, struct.pack("<i", values["sunspot_turns"])),
        (0x0093A95C, struct.pack("<i", values["pbem"])),
        (0x00703DE8, struct.pack("<i", values["session_pending"])),
        (0x0093F660, struct.pack("<i", values["multiplayer"])),
        (0x00939284, struct.pack("<i", values["current_player"])),
        (0x009A6524, struct.pack("<i", guild_owner - 1)),
        (0x009A64E8, bytes([values["human_mask"], values["living_mask"], 0, 0])),
    ]
    if guild_owner:
        fixture.append((BASES + (guild_owner - 1) * BASE_STRIDE + 4, bytes([guild_owner])))
    for owner, commlinks, alternate in zip(SLOTS, values["commlink_masks"], values["alternate_contact_masks"]):
        row = [0] * 8
        for target in SLOTS:
            if commlinks & (1 << target):
                row[target] |= 8
            if alternate & (1 << target):
                row[target] |= 0x08000000
        fixture.append((0x0096C9F8 + owner * FACTION_STRIDE, struct.pack("<8I", *row)))
    rows = []
    for slot in SLOTS:
        result = oracle.execute(ALGORITHM, (slot, 0), fixture, function=CAN_CALL, allow_argument_writes=True)
        if result not in (0, 1):
            raise ProbeError("can_call_council returned a non-boolean value")
        rows.append({"faction": slot, "can_convene": bool(result)})
    return {"factions": rows}


def observe(oracle, values):
    return census(oracle, values) if values["operation"] == "generators" else convening(oracle, values)


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, (GENERATORS, FACILITY_BIT, CAN_CALL), validate_case, observe))
