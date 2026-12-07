"""Measure ranked base commerce from the pinned Classic executable."""

from collections import Counter
import struct

from classic_smac.tiles import BASE_TABLE as BASES, BASE_STRIDE as BASE_SIZE, FACTION_STRIDE
from base_lifecycle.commerce_original import RELATIONS, SLOTS
from unicorn_runtime import ProbeError


TECH_EFFECTS = 0x5D22E0
BASE_ENERGY = 0x500880
AFTER_RANKING_CURRENT = 0x50095A
AFTER_RANKING_PEER = 0x5009E2
AFTER_COMMERCE = 0x500B24
FACTIONS = 0x95D1A8
RULE_STRIDE = 0x59C
EFFECTIVE_COMMERCE = 0x95D4AC
IMPORTS = 0x918618
EXPORTS = 0x9185F8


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
        for field in (0xB4, 0xC4):
            struct.pack_into("<i", bases, offset + field, energy)
    runtime.write(BASES, bytes(bases))
    techs = bytearray(89 * 44)
    for i in range(89):
        struct.pack_into("<ii", techs, i * 44 + 36, -1, -1)
        if i < data["commerce_tech_count"]:
            struct.pack_into("<I", techs, i * 44, 4)
    runtime.write(0x9B7BA8, bytes(techs))
    owners = bytearray(89)
    for slot in SLOTS:
        runtime.write(0x95A9CC + slot * RULE_STRIDE, bytes(12))
    for f in data["factions"]:
        slot = f["slot"]
        offset = slot * FACTION_STRIDE
        runtime.write(0x95A9CC + slot * RULE_STRIDE,
                      struct.pack("<iii", f["rule_commerce"], 0, 0))
        runtime.write(0x95D3F4 + offset, word(f["pending_economy"]))
        runtime.write(0x95D268 + offset, word(f["sanction_turns"]))
        runtime.write(0x95E200 + offset, word(counts[slot]))
        for i in range(f["owned_commerce_techs"]):
            owners[i] |= 1 << slot
    runtime.write(0x95A0FC, bytes(owners))
    for rel in data["relations"]:
        peer = rel["peer"]
        forward = RELATIONS[rel["forward"]] | (0x40000 if rel["atrocity_victim"] else 0)
        runtime.write(0x95D1C0 + FACTION_STRIDE * current_owner + 4 * peer, word(forward))
        runtime.write(0x95D1C0 + FACTION_STRIDE * peer + 4 * current_owner,
                      word(RELATIONS[rel["reverse"]]))
    runtime.write(0x95A01C, word(-1) * 33)
    for address, value in ((0x6AAE18, current), (0x918720, BASES + BASE_SIZE * current),
                           (0x918724, 0), (0x959FD4, len(data["bases"])),
                           (0x918688, data["convoy_energy"]), (0x918698, 0),
                           (0x9BA424, data["commerce_tech_count"]), (0x95A0A0, data["governor"]),
                           (0x95A0B0, data["trade_passes"]), (0x95A0B4, data["trade_repeals"]),
                           (0x95A02C, data["empath_guild_base"])):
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
        stack = emu.reg_read(rt._regs.UC_X86_REG_ESP)
        if address == AFTER_RANKING_CURRENT:
            rank = rt.read_int(stack + 0x24)
        else:
            slot = emu.reg_read(rt._regs.UC_X86_REG_ESI)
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
        "energy_intake_after_trade": rt.read_int(BASES + BASE_SIZE * data["current_base"] + 0xC4),
    }
