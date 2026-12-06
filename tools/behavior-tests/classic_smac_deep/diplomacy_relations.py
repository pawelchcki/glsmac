"""Classic directed diplomacy updates and seven-faction council queries."""

import struct

from classic_smac.combat import BASE_OWNER, BASE_STRIDE, FACTION_RULE_STRIDE, FACTION_STRIDE
from diplomacy_probe import council_original as council
from diplomacy_probe import friction_original as friction
from original import ProbeError


CAUSE = ("cause_friction", 0x54F070, 0x54F0CC)
MOOD = ("get_mood", 0x54F0D0, 0x54F12B)
PATIENCE = ("get_patience", 0x54F180, 0x54F1E2)
FRICTION = 0x95D200
STATUS = 0x95D1C0
CACHE = 0x949754
CACHE_OWNER = 0x949764
CACHE_PARTNER = 0x949760

VOTES = ("council_votes", 0x53FA00, 0x53FAC2)
ELIGIBLE = ("eligible", 0x53FAD0, 0x53FB20)
FACTIONS = range(1, 8)
BASE_COUNT = 0x959FD4
LIVING_MASK = 0x959FF1
EMPATH_GUILD_BASE = 0x95A02C
CLINICAL_IMMORTALITY_BASE = 0x95A084
FACTION_RULE_FLAGS = 0x95A9D0


def observe_friction(oracle, values):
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
        _, state = oracle.execute(friction.ALGORITHM, (owner, partner, delta), fixture, function=CAUSE,
                                  mutable=ranges, readback=ranges)
        stored, cached = (struct.unpack("<i", word)[0] for word in state)
        fixture = fixed + tuple(zip(addresses, state, strict=True))
        mood = oracle.execute(friction.ALGORITHM, (cached,), function=MOOD)
        # Native get_patience takes the partner first, then the relationship owner.
        patience = oracle.execute(friction.ALGORITHM, (partner, owner), fixture, function=PATIENCE)
        reverse_patience = oracle.execute(friction.ALGORITHM, (owner, partner), fixture, function=PATIENCE)
        checkpoints.append({"friction": stored, "cached": cached, "mood": mood,
                            "patience": patience, "reverse_patience": reverse_patience})
    return {"checkpoints": checkpoints}


def fixture(values):
    bases = values["bases"]
    living_mask = sum(1 << owner for owner in values["living"])
    controls = [
        (LIVING_MASK, bytes([living_mask])),
        (BASE_COUNT, struct.pack("<i", len(bases))),
        (EMPATH_GUILD_BASE, struct.pack("<i", values["empath_guild_base"])),
        (CLINICAL_IMMORTALITY_BASE, struct.pack("<i", values["clinical_immortality_base"])),
    ]
    for index, (owner, population) in enumerate(bases):
        controls.append((BASE_OWNER + BASE_STRIDE * index, struct.pack("<Bxb", owner, population)))
    by_owner = {row["faction"]: row["multipliers"] for row in values["vote_rules"]}
    for owner in FACTIONS:
        multipliers = by_owner.get(owner, [])
        flags = 0
        # Native fields: rule flags, count, eight rule IDs and eight first arguments.
        entries = len(multipliers)
        rule_record = struct.pack("<ii8i8i", flags, entries,
                                  *([council.RULE_VOTES] * entries + [0] * (8 - entries)),
                                  *(multipliers + [0] * (8 - entries)))
        controls.append((FACTION_RULE_FLAGS + owner * FACTION_RULE_STRIDE, rule_record))
    return controls


def observe_council(oracle, values):
    controls = fixture(values)
    factions = []
    for owner in FACTIONS:
        args = (owner,)
        votes = oracle.execute(council.ALGORITHM, args, controls, function=VOTES)
        eligible = oracle.execute(council.ALGORITHM, args, controls, function=ELIGIBLE,
                                  dependencies=(VOTES[1:],), instruction_limit=10_000)
        if eligible not in (0, 1):
            raise ProbeError("eligible returned a non-boolean value")
        factions.append({"faction": owner, "votes": votes, "eligible": bool(eligible)})
    return {"factions": factions}
