"""Observe original council vote weights and candidate eligibility for seven factions."""

import struct

from combat.trace_runner import run_adapter
from original import EXPANSION_ENABLED, ProbeError, _integer
from protocol import ProtocolError, _fields


ALGORITHM = "diplomacy.council_votes_and_eligibility.v1"
VOTES = ("council_votes", 0x0052AD30, 0x0052AE19)
ELIGIBLE = ("eligible", 0x0052AE20, 0x0052AEA4)
FACTIONS = range(1, 8)
BASE_COUNT = 0x009A64CC
BASE_OWNER = 0x0097D044
BASE_STRIDE = 0x134
LIVING_MASK = 0x009A64E9
EMPATH_GUILD_BASE = 0x009A6524
CLINICAL_IMMORTALITY_BASE = 0x009A657C
FACTION_RULE_FLAGS = 0x00946F58
FACTION_RULE_STRIDE = 0x59C
RULE_ALIEN = 0x80
RULE_VOTES = 11


def faction_list(values, field):
    if not isinstance(values, list) or len(values) > 7:
        raise ProtocolError(f"{field} must list up to seven factions")
    for value in values:
        _integer(value, 1, 7, field)
    if len(set(values)) != len(values):
        raise ProtocolError(f"duplicate faction in {field}")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported council contract")
    values = case["input"]
    _fields(values, {"bases", "empath_guild_base", "clinical_immortality_base",
                     "expansion", "aliens", "living", "vote_rules"})
    if type(values["expansion"]) is not bool:
        raise ProtocolError("expansion must be boolean")
    for field in ("living", "aliens"):
        faction_list(values[field], field)
    bases = values["bases"]
    if not isinstance(bases, list) or len(bases) > 16:
        raise ProtocolError("expected at most sixteen bases")
    for base in bases:
        if not isinstance(base, list) or len(base) != 2:
            raise ProtocolError("expected [owner, population] base")
        _integer(base[0], 1, 7, "base owner")
        _integer(base[1], 1, 127, "base population")
    for field in ("empath_guild_base", "clinical_immortality_base"):
        _integer(values[field], -1, len(bases) - 1, field)
    rows = values["vote_rules"]
    if not isinstance(rows, list) or len(rows) > 7:
        raise ProtocolError("expected up to seven vote rule rows")
    owners = []
    for row in rows:
        _fields(row, {"faction", "multipliers"})
        owners.append(row["faction"])
        multipliers = row["multipliers"]
        if not isinstance(multipliers, list) or not 1 <= len(multipliers) <= 8:
            raise ProtocolError("expected one to eight VOTES multipliers")
        for multiplier in multipliers:
            _integer(multiplier, -1, 4, "VOTES multiplier")
    faction_list(owners, "vote_rules")
    return values


def fixture(values):
    bases = values["bases"]
    living_mask = sum(1 << owner for owner in values["living"])
    controls = [
        (EXPANSION_ENABLED, struct.pack("<i", values["expansion"])),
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
        flags = RULE_ALIEN if owner in values["aliens"] else 0
        # Native fields: rule flags, count, eight rule IDs and eight first arguments.
        entries = len(multipliers)
        rule_record = struct.pack("<ii8i8i", flags, entries,
                                  *([RULE_VOTES] * entries + [0] * (8 - entries)),
                                  *(multipliers + [0] * (8 - entries)))
        controls.append((FACTION_RULE_FLAGS + owner * FACTION_RULE_STRIDE, rule_record))
    return controls


def observe(oracle, values):
    controls = fixture(values)
    factions = []
    for owner in FACTIONS:
        args = (owner,)
        votes = oracle.execute(ALGORITHM, args, controls, function=VOTES)
        eligible = oracle.execute(ALGORITHM, args, controls, function=ELIGIBLE,
                                  dependencies=(VOTES[1:],), instruction_limit=10_000)
        if eligible not in (0, 1):
            raise ProbeError("eligible returned a non-boolean value")
        factions.append({"faction": owner, "votes": votes, "eligible": bool(eligible)})
    return {"factions": factions}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, (VOTES, ELIGIBLE), validate_case, observe))
