"""Run policy, hurry and base accounting in one Classic SMAC memory image."""

import struct

from chained_scenarios import economy_original as contract
from classic_smac import economy_energy as allocation, economy_hurry as hurry, tiles
from classic_smac.tiles import BASE_TABLE as BASE, BASE_STRIDE, FACTION_STRIDE, HALF_WIDTH, MAP_POINTER
from classic_smac_deep import ecology_garrison as base_turn
from unicorn_runtime import ProbeError, STACK_BASE

from classic_smac_chained.runtime import run

ALGORITHM = contract.ALGORITHM
validate_case = contract.validate_case
OWNER = 1
OFFSET = OWNER * FACTION_STRIDE
TREASURY = 0x95D3C8 + OFFSET
SOCIAL_WINDOW = STACK_BASE + 0x2000
MAP = STACK_BASE
HURRY_STACK = STACK_BASE + 0x9000
# Only the base window's mineral-total field is accessed in the confirmation.
HURRY_WINDOW = STACK_BASE + 0x5000 - 0x3FF68
SWITCH_ENTRY, SWITCH_QUOTED, SWITCH_PAID, SWITCH_RATED = 0x4C2BA0, 0x4C2BEF, 0x4C2D17, 0x4C2D47


def facilities(rt, base, *ids):
    bits = sum(1 << item for item in ids)
    rt.write(base + 140, bits.to_bytes(8, "little"))


def record_energy(rt, step):
    economy, psych, labs = contract.read_words(rt, BASE + 0xFC, 3)
    contract.stage(rt, step, economy=economy, psych=psych, labs=labs,
                   intake=rt.read_int(BASE + 0xC4), consumption=rt.read_int(BASE + 0xF4),
                   surplus=rt.read_int(BASE + 0xD4), inefficiency=rt.read_int(BASE + 0xE4))


def initialize(rt):
    rt.write(0x95D1A8, bytes(8 * FACTION_STRIDE))
    rt.write(0x95A4C8, bytes(8 * 1436))
    rt.write(BASE, bytes(2 * BASE_STRIDE))
    rt.write(0x95A01C, contract.words(*([-1] * 33)))
    rt.write(0x96DED0, bytes(4 * 212))
    for category, ratings in enumerate(contract.POLICY_RULES):
        rt.write(0x96DEF4 + 212 * category + 44, contract.words(*ratings))

    rt.write_int(SOCIAL_WINDOW + 0xCF4, OWNER)
    rt.write_int(MAP_POINTER, MAP)
    rt.write(0x9B8AF8, contract.words(16, 16))
    rt.write_int(HALF_WIDTH, 8)
    rt.write_int(0x9B8B14, 1)
    rt.write_int(0x9B8B10, 56)
    rt.write_int(0x959FF0, 1 << OWNER)
    rt.write_int(0x949308, 0)  # single player
    rt.write_int(0x959FC8, 0)
    rt.write_int(base_turn.BASE_ID, 0)
    rt.write_int(base_turn.CURRENT_BASE, BASE)
    rt.write_int(0x918724, 0)
    rt.write_int(0x959FD4, 2)
    rt.write_int(0x95E200 + OFFSET, 2)
    rt.write_int(0x95D504 + OFFSET, 36)
    rt.write_int(0x9B9540, 1)
    rt.write_int(0x9BA3D8, 1)
    rt.write(0x9BA440, contract.words(10, 10))
    rt.write_int(0x9B9528, 2)
    rt.write_int(0x9BA520, 10)
    rt.write_int(0x95A9BC + 1436 * OWNER, 100)
    rt.write_int(0x96E43C + 48 * 6, 12)
    rt.write(BASE, struct.pack("<hhBBB", 8, 8, OWNER, OWNER, 9))
    rt.write(BASE + BASE_STRIDE, struct.pack("<hhBBB", 0, 0, OWNER, OWNER, 2))
    facilities(rt, BASE + BASE_STRIDE, 1)
    rt.write_int(BASE + 0x40, 4)
    rt.write_int(BASE + 0x44, -6)
    rt.write_int(BASE + 0x50, -6)
    rt.write_int(BASE + 192, 32)
    rt.write_int(BASE + 120, (1 << 21) - 1)

    tile = bytearray(44)
    tile[0], tile[2], tile[7] = 0x60, 15, 0xFF
    struct.pack_into("<I", tile, 8, 0x1000000 | 4)
    tiles = tile * 128
    for index in (0, 8 * 8 + 4):
        p = index * 44
        tiles[p + 2] = tiles[p + 7] = OWNER
        struct.pack_into("<I", tiles, p + 8, 1)
    rt.write(MAP, bytes(tiles))
    designs = bytearray(52 * len(contract.KINDS))
    for index, kind in enumerate(contract.KINDS):
        p = index * 52
        abilities = {"clean_infantry": 0x10000, "police_infantry": 0x400000}
        struct.pack_into("<I", designs, p + 32, abilities.get(kind, 0))
        designs[p + 36] = int(kind == "aircraft")
        designs[p + 42] = 0 if kind == "aircraft" else 2
    rt.write(base_turn.PROTOTYPES, bytes(designs))
    rt.write_int(0x9B7141, 0)
    rt.write_int(0x9B7141 + 144, 2)
    rt.write_int(0x9B6FB0, 1)
    rt.write(0x918680, bytes(16))
    rt.write(0x918690, bytes(16))

    def confirm(_this, args):
        if rt.read(args[1], 32).split(b"\0")[0] != b"UPHEAVAL":
            raise ProbeError("unexpected policy confirmation")
        return 1

    def refresh(_this, args):
        esp = rt._emu.reg_read(rt._regs.UC_X86_REG_ESP)
        if args != (1,) or rt.read_int(esp) != 0x54E4FD:
            raise ProbeError("unexpected screen refresh caller")
        return 0

    rt.add_stub(0x499B70, confirm, argument_count=5, callee_pops=False)
    rt.add_stub(0x5286E0, refresh, argument_count=1, callee_pops=True)

    def checkpoint(emu, pc, _size, _context):
        if pc == SWITCH_QUOTED:
            contract.stage(rt, "switch_quote", cost=emu.reg_read(rt._regs.UC_X86_REG_EDI),
                           treasury=rt.read_int(TREASURY))
        elif pc == SWITCH_PAID:
            contract.stage(rt, "switch_payment", treasury=rt.read_int(TREASURY),
                           ledger=rt.read_int(TREASURY + 40),
                           pending_models=contract.read_words(rt, TREASURY + 8, 4))
        elif pc == allocation.SPLIT:
            record_energy(rt, "energy_split")
        elif pc == allocation.FACILITIES_DONE:
            record_energy(rt, "energy_facilities")

    for pc in (SWITCH_QUOTED, SWITCH_PAID, allocation.SPLIT, allocation.FACILITIES_DONE):
        rt._emu.hook_add(rt._uc.UC_HOOK_CODE, checkpoint, begin=pc, end=pc)


def observe(rt, d):
    rt.checkpoints = []
    rt.write(SOCIAL_WINDOW + 0xCF8, contract.words(*d["models"]))
    rt.write_int(0x95D1B0 + OFFSET, d["difficulty"])
    rt.write_int(0x959FCC, d["difficulty"])
    opening_credits = 2000 if d["payment"] == "full" else 120
    rt.write_int(TREASURY, opening_credits)
    rt.write_int(0x944620, opening_credits)
    rt.write_int(BASE + 0xB4, d["intake"])
    rt.write_int(BASE + 0xC4, d["intake"])
    rt.write(0x95D4CC + OFFSET, contract.words(d["psych_tenths"], 3))
    facilities(rt, BASE, *contract.FACILITIES[d["facilities"]])
    n = len(d["units"])
    rt.write_int(0x959FD0, n)
    rt.write_int(MAP + (8 * 8 + 4) * 44 + 8, 3 if n else 1)
    for i, kind in enumerate(d["units"]):
        record = bytearray(52)
        struct.pack_into("<hh", record, 0, 8, 8)
        struct.pack_into("<h", record, 10, contract.KINDS.index(kind))
        record[14] = OWNER
        struct.pack_into("<hhh", record, 46, 0, i + 1 if i + 1 < n else -1, i - 1)
        rt.write(base_turn.VEHICLES + i * 52, bytes(record))

    rt.segment(SWITCH_ENTRY, (SWITCH_RATED,), registers={"ECX": SOCIAL_WINDOW})
    contract.stage(rt, "policy_ratings", ratings=contract.read_words(rt, TREASURY + 44, 11),
                   current_models=contract.read_words(rt, TREASURY + 24, 4))

    rt.write_int(HURRY_STACK + 0x24, HURRY_WINDOW)
    rt.segment(hurry.QUOTE, (hurry.QUOTED,), registers={"ESP": HURRY_STACK, "EDI": 0})
    quote = rt._emu.reg_read(rt._regs.UC_X86_REG_EDI)
    treasury = rt.read_int(TREASURY)
    contract.stage(rt, "hurry_quote", cost=quote, target=rt.read_int(HURRY_STACK + 0x20),
                   minerals=rt.read_int(BASE + 0x40), treasury=treasury)
    if quote <= 0 or (d["payment"] == "full" and quote > treasury):
        raise ProbeError("cannot confirm the original hurry quote")
    if d["payment"] == "full":
        payment_entry = hurry.FULL
    else:
        if d["payment"] > quote:
            raise ProbeError("partial request exceeds the original quote")
        rt.write_int(0x9C39A4, d["payment"])
        payment_entry = hurry.PARTIAL
    rt.segment(payment_entry, (hurry.PAID,), registers={
        "ESP": HURRY_STACK, "EBX": HURRY_WINDOW, "ESI": OFFSET,
    })
    contract.stage(rt, "hurry_payment", treasury=rt.read_int(TREASURY),
                   minerals=rt.read_int(BASE + 0x40), partial=bool(rt.read_int(BASE + 0x30) & 0x40000000))

    rt.segment(allocation.ENTRY, (allocation.BEFORE_MOOD,))
    record_energy(rt, "energy_final")
    rt.cdecl(base_turn.SUPPORT[1])
    contract.stage(rt, "support", eligible=rt.read_int(0x9186A8), charged=rt.read_int(0x9186A4),
                   upkeep=rt.read_int(0x91867C), pacifism=rt.read_int(0x9186A0),
                   unit_flags=[rt.read_int(base_turn.VEHICLES + 52 * i + 4) for i in range(n)])
    rt.segment(base_turn.RADIUS[1], (base_turn.RADIUS[2],))
    contract.stage(rt, "radius_scan", terraform_weight=rt.read_int(BASE + 72))
    rt.cdecl(base_turn.MINERALS[1])
    contract.stage(rt, "minerals", intake=rt.read_int(BASE + 192), consumption=rt.read_int(BASE + 240),
                   inefficiency=rt.read_int(BASE + 224), surplus=rt.read_int(BASE + 208),
                   final_surplus=rt.read_int(BASE + 148), eco_damage=rt.read_int(BASE + 72))
    rt.cdecl(base_turn.PSYCH[1])
    contract.stage(rt, "psych", spending=rt.read_int(BASE + 256),
                   rows=[[rt.read_int(a + 4 * i) for a in base_turn.ROWS.values()] for i in range(5)],
                   final=contract.read_words(rt, BASE + 276, 3))
    return {"checkpoints": rt.checkpoints}


if __name__ == "__main__":
    sources = (contract, allocation, hurry, tiles, base_turn)
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize,
                         extra_sources=[module.__file__ for module in sources]))
