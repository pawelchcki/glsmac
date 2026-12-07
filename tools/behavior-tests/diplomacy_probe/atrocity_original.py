"""Observe two-party atrocity and major-atrocity penalties and faction reputation."""

import struct

from combat.trace_runner import run_adapter
from original import FACTION_STRIDE, IMAGE_BASE
from protocol import ProtocolError, _fields

ALGORITHM = "diplomacy.two_party_atrocity.v1"
ATROCITY = ("atrocity", 0x55EEE0, 0x55F44F)
MAJOR = ("major_atrocity", 0x55F450, 0x55F76A)
REPUTATION = ("reputation", 0x53A100, 0x53A14D)
PARSERS = (("parse_says", 0x625EC0, 0x625F1A), ("parse_num", 0x625E30, 0x625E4D),
           ("strcat", 0x645470, 0x645550))
STATUS = 0x96C9F8
AGENDA = 0x96CA18
BLEMISHES = 0x96CB04
GIFTS = 0x96CB0C
FACTION_RULE_STRIDE = 0x59C
NOTICE_KEY = 0x68E76C


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported atrocity algorithm")
    values = case["input"]
    bounds = {"actor": (1, 7), "victim": (1, 7), "repeals": (0, 10), "reinstatements": (0, 10),
              "atrocities": (0, 50), "major_atrocities": (0, 20), "blemishes": (0, 101),
              "gifts": (0, 110), "sanctions": (0, 1000), "difficulty": (0, 5),
              "actor_status": (0, 0xFFFFFFFF), "victim_status": (0, 0xFFFFFFFF),
              "victim_agenda": (0, 0xFFFFFFFF), "sunspots": (0, 20)}
    switches = ("actor_human", "skip_initial_check", "skip_species_check")
    _fields(values, {*bounds, *switches, "event"})
    for key, (low, high) in bounds.items():
        if type(values[key]) is not int or not low <= values[key] <= high:
            raise ProtocolError(f"invalid {key}")
    if any(type(values[key]) is not bool for key in switches):
        raise ProtocolError("atrocity switches must be booleans")
    if values["actor"] == values["victim"] or values["event"] not in ("ordinary", "major"):
        raise ProtocolError("expected distinct participants and an ordinary or major event")
    return values


def word(value):
    return struct.pack("<I", value & 0xFFFFFFFF)


def observe(oracle, v):
    actor, victim = v["actor"], v["victim"]
    a, b = actor * FACTION_STRIDE, victim * FACTION_STRIDE
    actor_status = STATUS + a + 4 * victim
    gifts = GIFTS + a + 4 * victim
    # Every persistent game field writable in this fixture has a named readback.
    fields = {
        "victim_status": (STATUS + b + 4 * actor, v["victim_status"]),
        "victim_agenda": (AGENDA + b + 4 * actor, v["victim_agenda"]),
        "victim_player_flags": (0x96C9E0 + b, 0),
        "atrocities": (0x96CBB4 + a, v["atrocities"]),
        "major_atrocities": (0x96CBB8 + a, v["major_atrocities"]),
        "blemishes": (BLEMISHES + a, v["blemishes"]),
        "sanctions": (0x96CAA0 + a, v["sanctions"]),
        "notice_turns_slot": (0x9BB598, -1),
    }
    observed = tuple((address, address + 4) for address, _ in fields.values())
    fixture = [(address, word(value)) for address, value in fields.values()]
    fixture += [
        (actor_status, word(v["actor_status"])), (gifts, word(v["gifts"])),
        (0x96C9E8 + a, word(v["difficulty"])), (0x9A6638, word(v["repeals"])),
        (0x9A663C, word(v["reinstatements"])), (0x9A6800, word(v["sunspots"])),
        (0x939284, word(victim)), (0x9A6488, word(1)),
        (0x9A64E8, bytes([(1 << victim) | (int(v["actor_human"]) << actor),
                           (1 << victim) | (1 << actor), 0, 0])),
    ]
    for faction in range(1, 8):
        if faction not in (actor, victim):
            fixture.append((STATUS + FACTION_STRIDE * faction + 4 * actor, word(0)))
    # The alien actor runs the original sanction path without a tip window.
    for slot in (actor, victim):
        offset = FACTION_RULE_STRIDE * slot
        fixture.extend(((0x946F58 + offset, bytes([0x80 if slot == actor else 0])),
                        (0x946A50 + offset, word(0)), (0x946A84 + offset, b"B\0\0\0"),
                        (0x946A9C + offset, b"A\0\0\0")))
    key_offset = NOTICE_KEY - IMAGE_BASE
    fixture.append((NOTICE_KEY, oracle.image[key_offset:key_offset + 12]))
    scratch = [(0x9BBFEC, 8), (0x9BB5C0, 16), (0x9BB570, 16), (0x9B86A0, 32)]
    scratch.extend((0x9BB5E8 + 256 * slot, 4) for slot in range(4))
    fixture.extend((address, bytes(size)) for address, size in scratch)
    writable = observed + tuple((address, address + size) for address, size in scratch)

    function = MAJOR if v["event"] == "major" else ATROCITY
    arguments = (actor, victim)
    dependencies = ()
    if function == ATROCITY:
        arguments += (int(v["skip_initial_check"]), int(v["skip_species_check"]))
        dependencies = tuple(fn[1:] for fn in (MAJOR, *PARSERS))
    _, result = oracle.execute(ALGORITHM, arguments, fixture, function=function,
                               dependencies=dependencies, mutable=writable, readback=observed,
                               allow_argument_writes=True, instruction_limit=3000)
    output = {name: int.from_bytes(raw, "little", signed=name == "notice_turns_slot")
              for name, raw in zip(fields, result, strict=True)}
    output["reputation"] = oracle.execute(ALGORITHM, (actor, victim),
                                          ((BLEMISHES + a, word(output["blemishes"])),
                                           (gifts, word(v["gifts"]))), function=REPUTATION)
    return output


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, (ATROCITY, MAJOR, REPUTATION, *PARSERS),
                                 validate_case, observe))
