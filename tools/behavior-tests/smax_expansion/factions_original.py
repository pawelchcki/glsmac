"""Observe expansion faction abilities and garrison psych from original instructions."""

from pathlib import Path
import struct

from economy import blocks, economy_garrison_original as garrison
from economy.reference_runner import run_contract
from original import FACTION_STRIDE, OriginalOracle, ProbeError, _integer
from protocol import ProtocolError, _fields
from smax_expansion import faction_tech

ALGORITHM = "smax.faction_rule_effects.v1"
HAS_ABILITY = ("has_abil", 0x005BF1F0, 0x005BF310)
HAS_TECH = ("has_tech", 0x005B9F20, 0x005B9F89)
RULE_FLAGS = 0x00946F58
RULE_STRIDE = 1436
NETHACK_HOST = 0x009A659C
FUNCTIONS = (HAS_ABILITY, HAS_TECH, garrison.PSYCH,
             *(fn for fn in garrison.FUNCTIONS[2:] if fn[1] != HAS_ABILITY[1]), *faction_tech.FUNCTIONS)
GATES = ("always", "never", "known", "rival", "unowned", "disabled")
# Basic design ID, chassis slot, weapon slot, plan, installed abilities.
POLICE_UNITS = {
    "scout": (2, 0, 0, 3, 0), "mind_worms": (8, 0, 15, 1, 0),
    "isle": (9, 3, 15, 7, 0), "locusts": (10, 7, 15, 4, 1 << 5),
    "spore_launcher": (15, 0, 15, 0, 1 << 15), "police_infantry": (63, 0, 0, 2, 1 << 22),
    "sea_psi_defender": (61, 3, 15, 2, 0), "air_psi_defender": (62, 7, 15, 2, 0),
}


def valid_abilities(slots, field):
    if type(slots) is not list:
        raise ProtocolError(f"{field} must list ability slots")
    for slot in slots:
        _integer(slot, 0, 28, field)
    if sorted(set(slots)) != slots:
        raise ProtocolError(f"{field} must be unique and ascending")


def validate_input(data):
    if data.get("operation") in ("tech_share", "tech_conquest"):
        return faction_tech.validate(data)
    if data.get("operation") == "ability":
        _fields(data, {"operation", "design", "weapon", "alien", "installed", "query",
                       "free_rules", "nethack_owner"})
        for key, low, high in (("design", 0, 511), ("weapon", 0, 25), ("nethack_owner", -1, 7)):
            _integer(data[key], low, high, key)
        if type(data["alien"]) is not bool:
            raise ProtocolError("alien must be boolean")
        for field in ("installed", "query"):
            valid_abilities(data[field], field)
        rules = data["free_rules"]
        if type(rules) is not list or len(rules) > 8:
            raise ProtocolError("expected at most eight faction bonus rows")
        slots = set()
        for row in rules:
            if row is None:  # an unrelated bonus before, between or after FREEABIL rows
                continue
            _fields(row, {"slot", "gate"})
            _integer(row["slot"], 0, 28, "free slot")
            if row["slot"] in slots or row["gate"] not in GATES:
                raise ProtocolError("duplicate FREEABIL slot or unknown technology gate")
            slots.add(row["slot"])
    elif data.get("operation") == "psych":
        _fields(data, {"operation", "faction", "nodrone", "wormpolice", "brood_pit",
                       "population", "difficulty", "police", "psych", "garrison"})
        for key, low, high in (("faction", 1, 7), ("nodrone", 0, 4), ("population", 1, 32),
                               ("difficulty", 0, 5), ("police", -5, 5), ("psych", 0, 32)):
            _integer(data[key], low, high, key)
        for key in ("wormpolice", "brood_pit"):
            if type(data[key]) is not bool:
                raise ProtocolError(f"{key} must be boolean")
        roster = data["garrison"]
        if (type(roster) is not list or len(roster) > 8
                or any(type(name) is not str or name not in POLICE_UNITS for name in roster)):
            raise ProtocolError("expected up to eight supported garrison units")
    else:
        raise ProtocolError("unknown faction operation")
    return data


def mask(slots):
    return sum(1 << slot for slot in slots)


def ability(oracle, data):
    design = data["design"]
    owner = design // 64
    rules = data["free_rules"]
    ids, values = [0] * 8, [0] * 8
    techs = []
    fields = []
    for index, row in enumerate(rules):
        if row is None:
            continue
        slot, gate = row["slot"], row["gate"]
        ids[index], values[index] = 15, slot
        tech_id = 80 if slot == 26 else slot  # Adaptive Doctrine for Marine Detachment
        if gate == "always":
            tech_id = -1
        elif gate == "never":
            tech_id = -2
        else:
            owners = {"known": 1 << owner, "rival": 1 << (owner % 7 + 1),
                      "unowned": 0, "disabled": 1 << owner}
            techs.append(dict(id=tech_id, owners=owners[gate],
                              prerequisites=[-2, -2] if gate == "disabled" else [-1, -1]))
        fields.append((0x009AB550 + 28 * slot, struct.pack("<h", tech_id)))
    fields.extend(OriginalOracle.technology_fixture(techs))
    fields.extend((
        (RULE_FLAGS + RULE_STRIDE * owner, struct.pack("<ii8i8i", 0x80 if data["alien"] else 0,
                                                       len(rules), *ids, *values)),
        (0x009AB888 + 52 * design, struct.pack("<I", mask(data["installed"]))),
        (0x009AB88D + 52 * design, bytes([data["weapon"]])),
        (NETHACK_HOST, struct.pack("<i", -1 if data["nethack_owner"] < 0 else 3)),
    ))
    if data["nethack_owner"] >= 0:
        fields.append((0x0097D044 + 3 * 308, bytes([data["nethack_owner"]])))
    result = oracle.execute(ALGORITHM, (design, mask(data["query"])), fields, function=HAS_ABILITY,
                            dependencies=(HAS_TECH[1:],), allow_argument_writes=True,
                            timeout_microseconds=500000)
    if result not in (0, 1):
        raise ProbeError("has_abil returned a non-boolean value")
    return {"has_ability": bool(result)}


def psych(oracle, data):
    slot = data["faction"]
    base = bytearray(308)
    base[4:7] = bytes([slot, slot, data["population"]])
    struct.pack_into("<i", base, 260, data["psych"])
    if data["brood_pit"]:
        base[140 + 35 // 8] = 1 << (35 % 8)
    tiles = bytearray(44 * 8)
    roster = data["garrison"]
    tiles[0], tiles[2], tiles[8] = 0x60, slot, 3 if roster else 1
    designs = bytearray(52 * 64)
    for design, chassis, weapon, plan, installed in POLICE_UNITS.values():
        pos = 52 * design
        struct.pack_into("<IBB", designs, pos + 32, installed, chassis, weapon)
        designs[pos + 42] = plan
    fields = [(garrison.BASE, bytes(base)), (garrison.TILES, bytes(tiles)),
              (garrison.PROTOTYPES, bytes(designs)), (0x009A6514, b"\xff" * 256)]
    if roster:
        vehicles = bytearray(52 * len(roster))
        for index, kind in enumerate(roster):
            pos = index * 52
            struct.pack_into("<h", vehicles, pos + 10, POLICE_UNITS[kind][0])
            vehicles[pos + 14] = slot
            struct.pack_into("<hhh", vehicles, pos + 46, 0,
                             index + 1 if index + 1 < len(roster) else -1, index - 1)
        fields.append((garrison.VEHICLES, bytes(vehicles)))

    offset = FACTION_STRIDE * slot
    scalars = {
        0x0090EA30: garrison.BASE, 0x00689370: 0, 0x009A64E8: 1 << slot, 0x009A64C8: len(roster),
        0x0090EA34: 0, 0x0093F660: 0, 0x0094A30C: garrison.TILES, 0x00949870: 4, 0x00949874: 4,
        0x0068FAF0: 2, 0x0094A379: 0, 0x0094A379 + 3 * 144: 1, 0x0094A379 + 7 * 144: 2,
        0x0094AE68: 1, 0x0094AE68 + 15 * 16: -1, 0x00949888: 56, 0x0090E980: 0,
        0x0096CC38 + offset: 0, 0x0096CC40 + offset: data["police"],
        0x0096C9E8 + offset: data["difficulty"], 0x0096CC30 + offset: 0,
        0x0096DA3C + offset: 1, 0x0096CC0C + offset: 0,
    }
    fields.extend((address, struct.pack("<i", value)) for address, value in scalars.items())
    rule_base = RULE_FLAGS + slot * RULE_STRIDE
    fields.extend(((rule_base - 40, bytes(8)), (rule_base, struct.pack(
        "<iii", 0x40 if data["wormpolice"] else 0, int(data["nodrone"] > 0), 14)),
        (rule_base + 40, struct.pack("<i", data["nodrone"]))))
    names = tuple(garrison.ROWS)
    arrays = [(garrison.ROWS[name], bytes(20)) for name in names]
    rows = tuple((address, address + len(buf)) for address, buf in arrays)
    readback = (*rows, (garrison.BASE + 280, garrison.BASE + 292))
    _, outputs = oracle.execute(
        ALGORITHM, (), [*fields, *arrays], function=garrison.PSYCH,
        dependencies=tuple(fn[1:] for fn in garrison.FUNCTIONS[2:]),
        mutable=readback, readback=readback, instruction_limit=16000, timeout_microseconds=500000)
    columns = [struct.unpack("<5i", buf) for buf in outputs[:3]]
    return {"psych_rows": [dict(zip(names, row)) for row in zip(*columns)],
            "final": dict(zip(names, struct.unpack("<3i", outputs[3])))}


def observe(oracle, data):
    if data["operation"] == "ability":
        return ability(oracle, data)
    if data["operation"] == "psych":
        return psych(oracle, data)
    return faction_tech.observe(oracle, data)


if __name__ == "__main__":
    sources = [Path(module.__file__) for module in (garrison, faction_tech, blocks)]
    raise SystemExit(run_contract(__file__, ALGORITHM, validate_input, observe, FUNCTIONS, sources))
