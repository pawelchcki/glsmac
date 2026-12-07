"""Directed friction changes followed by mood and pact/treaty patience queries."""

import struct

from combat.trace_runner import run_adapter
from original import FACTION_STRIDE
from protocol import ProtocolError, _fields

ALGORITHM = "diplomacy.friction_mood_patience.v1"
CAUSE = ("cause_friction", 0x53A030, 0x53A08D)
MOOD = ("get_mood", 0x53A090, 0x53A0F5)
PATIENCE = ("get_patience", 0x53A150, 0x53A1B8)
FRICTION = 0x96CA38
STATUS = 0x96C9F8
CACHE = 0x93FA74
CACHE_OWNER = 0x93FAC0
CACHE_PARTNER = 0x93FABC


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported friction algorithm")
    values = case["input"]
    bounds = {"owner": (1, 7), "partner": (1, 7), "cache_owner": (-1, 7),
              "cache_partner": (-1, 7), "friction": (0, 20), "cached": (-128, 128),
              "status": (0, 0xFFFFFFFF), "reverse_status": (0, 0xFFFFFFFF)}
    _fields(values, {*bounds, "deltas"})
    for key, (low, high) in bounds.items():
        if type(values[key]) is not int or not low <= values[key] <= high:
            raise ProtocolError(f"invalid {key}")
    if values["owner"] == values["partner"]:
        raise ProtocolError("owner and partner must differ")
    deltas = values["deltas"]
    if not isinstance(deltas, list) or not 1 <= len(deltas) <= 4:
        raise ProtocolError("expected 1..4 ordered friction changes")
    if any(type(delta) is not int or not -128 <= delta <= 128 for delta in deltas):
        raise ProtocolError("invalid friction change")
    return values


def observe(oracle, values):
    owner, partner = values["owner"], values["partner"]
    forward = owner * FACTION_STRIDE + partner * 4
    reverse = partner * FACTION_STRIDE + owner * 4
    fixed = (
        (CACHE_OWNER, struct.pack("<i", values["cache_owner"])),
        (CACHE_PARTNER, struct.pack("<i", values["cache_partner"])),
        (STATUS + forward, struct.pack("<I", values["status"])),
        (STATUS + reverse, struct.pack("<I", values["reverse_status"])),
    )
    addresses = (FRICTION + forward, CACHE)
    ranges = tuple((address, address + 4) for address in addresses)
    state = tuple(struct.pack("<i", values[key]) for key in ("friction", "cached"))
    checkpoints = []
    for delta in values["deltas"]:
        fixture = fixed + tuple(zip(addresses, state, strict=True))
        _, state = oracle.execute(ALGORITHM, (owner, partner, delta), fixture, function=CAUSE,
                                  mutable=ranges, readback=ranges)
        stored, cached = (struct.unpack("<i", word)[0] for word in state)
        fixture = fixed + tuple(zip(addresses, state, strict=True))
        mood = oracle.execute(ALGORITHM, (cached,), function=MOOD)
        # Native get_patience takes the partner first, then the relationship owner.
        patience = oracle.execute(ALGORITHM, (partner, owner), fixture, function=PATIENCE)
        reverse_patience = oracle.execute(ALGORITHM, (owner, partner), fixture, function=PATIENCE)
        checkpoints.append({"friction": stored, "cached": cached, "mood": mood,
                            "patience": patience, "reverse_patience": reverse_patience})
    return {"checkpoints": checkpoints}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, (CAUSE, MOOD, PATIENCE), validate_case, observe))
