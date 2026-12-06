"""Measure ranked base commerce from the pinned Alien Crossfire executable."""

from collections import Counter
import struct

from base_lifecycle.runtime import BASE as BASES, BASE_STRIDE as BASE_SIZE, FACTION_STRIDE, run
from original import _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import ProbeError


ALGORITHM = "base_lifecycle.ranked_commerce.v1"
TECH_EFFECTS = 0x5BAE60
BASE_ENERGY = 0x4EB560
AFTER_RANKING_CURRENT = 0x4EB646
AFTER_RANKING_PEER = 0x4EB6CB
AFTER_COMMERCE = 0x4EB835
FACTIONS = 0x96C9E0
RULE_STRIDE = 0x59C
EFFECTIVE_COMMERCE = 0x96CCE4
IMPORTS = 0x90EA10
EXPORTS = 0x90E964
SLOTS = range(1, 8)
RELATIONS = {"none": 0, "truce": 4, "vendetta": 16, "treaty": 2, "pact": 3,
             "pact_bit_only": 1}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported commerce contract")
    data = case["input"]
    _fields(data, {"bases", "current_base", "factions", "relations", "governor",
                   "trade_passes", "trade_repeals", "commerce_tech_count", "convoy_energy",
                   "empath_guild_base", "planetary_energy_grid_base"})
    for key, low, high in (("governor", -1, 7), ("trade_passes", 0, 5), ("trade_repeals", 0, 5),
                           ("commerce_tech_count", 0, 8), ("convoy_energy", 0, 64)):
        _integer(data[key], low, high, key)
    if not isinstance(data["factions"], list) or not 1 <= len(data["factions"]) <= 7:
        raise ProtocolError("expected one to seven faction records")
    slots = set()
    for faction in data["factions"]:
        _fields(faction, {"slot", "rule_commerce", "pending_economy", "owned_commerce_techs",
                          "sanction_turns", "alien"})
        for key, low, high in (("slot", 1, 7), ("rule_commerce", 0, 4), ("pending_economy", -4, 8),
                               ("owned_commerce_techs", 0, data["commerce_tech_count"]),
                               ("sanction_turns", 0, 1000)):
            _integer(faction[key], low, high, key)
        if faction["slot"] in slots or type(faction["alien"]) is not bool:
            raise ProtocolError("duplicate faction slot or invalid alien flag")
        slots.add(faction["slot"])
    bases = data["bases"]
    if not isinstance(bases, list) or not 1 <= len(bases) <= 24:
        raise ProtocolError("expected one to 24 base records")
    for base in bases:
        if not isinstance(base, list) or len(base) != 2:
            raise ProtocolError("base must be [owner, energy intake]")
        _integer(base[0], 1, 7, "base owner")
        _integer(base[1], 0, 2048, "base energy intake")
        if base[0] not in slots:
            raise ProtocolError("base owner has no faction record")
    for key, low in (("current_base", 0), ("empath_guild_base", -1), ("planetary_energy_grid_base", -1)):
        _integer(data[key], low, len(bases) - 1, key)
    owner = bases[data["current_base"]][0]
    relations = data["relations"]
    if not isinstance(relations, list) or len(relations) > 6:
        raise ProtocolError("expected at most six trade partners")
    peers = set()
    for relation in relations:
        _fields(relation, {"peer", "forward", "reverse", "atrocity_victim"})
        peer = relation["peer"]
        _integer(peer, 1, 7, "peer")
        if peer not in slots or peer == owner or peer in peers:
            raise ProtocolError("invalid or duplicate trade partner")
        peers.add(peer)
        for key in ("forward", "reverse"):
            if not isinstance(relation[key], str) or relation[key] not in RELATIONS:
                raise ProtocolError(f"unknown {key} relation")
        if type(relation["atrocity_victim"]) is not bool:
            raise ProtocolError("atrocity_victim must be boolean")
    return data


def word(value):
    return struct.pack("<i", value)


def prepare(runtime, data):
    current = data["current_base"]
    current_owner = data["bases"][current][0]
    counts = Counter(owner for owner, _ in data["bases"])
    runtime.write(FACTIONS, bytes(8 * FACTION_STRIDE))
    bases = bytearray(len(data["bases"]) * BASE_SIZE)
    for index, (owner, energy) in enumerate(data["bases"]):
        offset = index * BASE_SIZE
        struct.pack_into("<hhBBB", bases, offset, index * 2, 0, owner, owner, 1)
        for field in (0xB8, 0xC8):
            struct.pack_into("<i", bases, offset + field, energy)
    runtime.write(BASES, bytes(bases))
    techs = bytearray(89 * 44)
    for i in range(89):
        struct.pack_into("<ii", techs, i * 44 + 36, -1, -1)
        if i < data["commerce_tech_count"]:
            struct.pack_into("<I", techs, i * 44, 4)
    runtime.write(0x94F358, bytes(techs))
    owners = bytearray(89)
    for slot in SLOTS:
        runtime.write(0x946F54 + slot * RULE_STRIDE, bytes(12))
    for f in data["factions"]:
        slot = f["slot"]
        offset = slot * FACTION_STRIDE
        runtime.write(0x946F54 + slot * RULE_STRIDE,
                      struct.pack("<iii", f["rule_commerce"], 0x80 if f["alien"] else 0, 0))
        runtime.write(0x96CC2C + offset, word(f["pending_economy"]))
        runtime.write(0x96CAA0 + offset, word(f["sanction_turns"]))
        runtime.write(0x96DA3C + offset, word(counts[slot]))
        for i in range(f["owned_commerce_techs"]):
            owners[i] |= 1 << slot
    runtime.write(0x9A6670, bytes(owners))
    for rel in data["relations"]:
        peer = rel["peer"]
        forward = RELATIONS[rel["forward"]] | (0x40000 if rel["atrocity_victim"] else 0)
        runtime.write(0x96C9F8 + FACTION_STRIDE * current_owner + 4 * peer, word(forward))
        runtime.write(0x96C9F8 + FACTION_STRIDE * peer + 4 * current_owner,
                      word(RELATIONS[rel["reverse"]]))
    runtime.write(0x9A6514, word(-1) * 64)
    for address, value in ((0x689370, current), (0x90EA30, BASES + BASE_SIZE * current),
                           (0x90EA34, 0), (0x9A64CC, len(data["bases"])), (0x9A6488, 1),
                           (0x90E944, data["convoy_energy"]), (0x90E90C, 0),
                           (0x949734, data["commerce_tech_count"]), (0x9A6614, data["governor"]),
                           (0x9A6624, data["trade_passes"]), (0x9A6628, data["trade_repeals"]),
                           (0x9A6524, data["empath_guild_base"]),
                           (0x9A65A4, data["planetary_energy_grid_base"])):
        runtime.write(address, word(value))
    for address in (IMPORTS, EXPORTS):
        runtime.write(address, word(-1) * 7)


def observe(rt, data):
    prepare(rt, data)
    for faction in data["factions"]:
        rt.cdecl(TECH_EFFECTS, faction["slot"])

    rank = None
    partners = []

    def observe_rank(emu, address, _size, _user_data):
        nonlocal rank
        frame = emu.reg_read(rt._regs.UC_X86_REG_EBP)
        if address == AFTER_RANKING_CURRENT:
            rank = rt.read_int(frame - 0x10)
        else:
            slot = rt.read_int(frame - 0x14)
            result = emu.reg_read(rt._regs.UC_X86_REG_EAX)
            partners.append({"faction": slot, "base": -1 if result == 0xFFFFFFFF else result})

    # Observe the caller's rank and the original base_rank return value in place.
    hooks = [rt._emu.hook_add(rt._uc.UC_HOOK_CODE, observe_rank, begin=point, end=point)
             for point in (AFTER_RANKING_CURRENT, AFTER_RANKING_PEER)]
    try:
        rt.segment(BASE_ENERGY, [AFTER_COMMERCE])
    finally:
        for hook in hooks:
            rt._emu.hook_del(hook)
    if rank is None:
        raise ProbeError("missed original current-base rank")
    return {
        "current_rank": rank, "partner_lookups": partners,
        "effective_commerce": [rt.read_int(EFFECTIVE_COMMERCE + slot * FACTION_STRIDE) for slot in SLOTS],
        "import_energy": list(struct.unpack("<7i", rt.read(IMPORTS, 28))),
        "export_energy": list(struct.unpack("<7i", rt.read(EXPORTS, 28))),
        "energy_intake_after_trade": rt.read_int(BASES + BASE_SIZE * data["current_base"] + 0xC8),
    }


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe))
