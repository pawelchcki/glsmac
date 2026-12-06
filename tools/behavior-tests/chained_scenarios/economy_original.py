"""Observe a confirmed social change and a base economy in one SMAX memory image."""

import struct

from base_lifecycle.runtime import BASE, BASE_STRIDE, FACTION_STRIDE, FRAME, run, set_facilities
from protocol import ProtocolError
from unicorn_runtime import ProbeError, STACK_BASE

ALGORITHM = "chained_scenarios.economy.v1"
OWNER = 1
OFFSET = OWNER * FACTION_STRIDE
TREASURY = 0x96CC00 + OFFSET
PENDING = TREASURY + 8
LEDGER = TREASURY + 40
RATINGS = TREASURY + 44
SOCIAL_WINDOW = STACK_BASE + 0x2000
MAP = STACK_BASE
VEHICLES = 0x952828
PROTOTYPES = 0x9AB868
HURRY_WINDOW = STACK_BASE + 0x5000 - 0x40B38
# Fictional rules for model 1 of the four independent categories.
POLICY_RULES = (
    (0, 0, 2, 0, 1, 2, 0, 0, 0, 0, 0),
    (2, -2, 0, 0, 0, 0, 0, -2, 0, 2, 0),
    (0, 2, -1, 1, 0, 0, 1, 1, -1, -1, 1),
    (0, 1, 0, 0, 0, -2, 1, 2, 2, 0, -1),
)
POLICIES = ((0, 0, 0, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0),
            (0, 1, 1, 0), (1, 0, 0, 1))
FACILITIES = {"bare": (), "bank_theatre": (7, 11), "tree_node": (13, 8)}
KINDS = ("infantry", "clean_infantry", "police_infantry", "aircraft")
GARRISONS = ((), ("infantry", "clean_infantry"),
             ("infantry", "aircraft", "infantry", "police_infantry", "infantry", "aircraft"))
PSYCH_ROWS = (0x90E984, 0x90E920, 0x90E94C)
ENERGY_SPLIT, ENERGY_FACILITIES, ENERGY_FINAL = 0x4EBA5A, 0x4EC16D, 0x4EC39A


def validate_case(case):
    d = case["input"]
    if case["algorithm"] != ALGORITHM or not isinstance(d, dict) or set(d) != {
        "models", "difficulty", "payment", "facilities", "intake", "psych_tenths", "units",
    }:
        raise ProtocolError("unknown economy chain or incorrect input fields")
    if (type(d["models"]) is not list or any(type(x) is not int for x in d["models"])
            or tuple(d["models"]) not in POLICIES):
        raise ProtocolError("unknown model vector")
    if (type(d["units"]) is not list or tuple(d["units"]) not in GARRISONS
            or type(d["facilities"]) is not str or d["facilities"] not in FACILITIES):
        raise ProtocolError("unknown garrison or facilities")
    for field, allowed in (("difficulty", (2, 4)), ("intake", (18, 54)), ("psych_tenths", (1, 4))):
        if type(d[field]) is not int or d[field] not in allowed:
            raise ProtocolError(f"unknown {field}")
    if d["payment"] != "full" and (type(d["payment"]) is not int or d["payment"] != 32):
        raise ProtocolError("unknown confirmation payment")


def words(*values):
    return struct.pack(f"<{len(values)}i", *values)


def read_words(rt, addr, n):
    return list(struct.unpack(f"<{n}i", rt.read(addr, n * 4)))


def stage(rt, name, **values):
    rt.checkpoints.append({"step": name, **values})


def energy(rt, name):
    economy, psych, labs = read_words(rt, BASE + 0x100, 3)
    stage(rt, name, economy=economy, psych=psych, labs=labs, intake=rt.read_int(BASE + 0xC8),
          consumption=rt.read_int(BASE + 0xF8), surplus=rt.read_int(BASE + 0xD8),
          inefficiency=rt.read_int(BASE + 0xE8))


def initialize(rt):
    rt.write(0x96C9E0, bytes(8 * FACTION_STRIDE))
    rt.write(0x946A50, bytes(8 * 1436))
    rt.write(BASE, bytes(2 * BASE_STRIDE))
    rt.write(0x9A6514, words(*([-1] * 64)))
    rt.write(0x94B000, bytes(4 * 212))
    for category, ratings in enumerate(POLICY_RULES):
        rt.write(0x94B000 + 212 * category + 36 + 44, words(*ratings))
    rt.write_int(SOCIAL_WINDOW + 0xCF4, OWNER)
    rt.write_int(0x94A30C, MAP)
    rt.write(0x949870, words(16, 16))
    rt.write_int(0x68FAF0, 8)
    rt.write_int(0x94988C, 1)
    rt.write_int(0x949888, 56)
    rt.write_int(0x9A64E8, 1 << OWNER)
    rt.write_int(0x9A6488, 1)
    rt.write_int(0x93F660, 0)
    rt.write_int(0x9A64C0, 0)
    rt.write_int(0x689370, 0)
    rt.write_int(0x90EA30, BASE)
    rt.write_int(0x90EA34, 0)
    rt.write_int(0x9A64CC, 2)
    rt.write_int(0x96DA3C + OFFSET, 2)
    rt.write_int(0x96CD3C + OFFSET, 36)
    rt.write_int(0x94A2B8, 1)
    rt.write_int(0x9502E0, 1)
    rt.write(0x949750, words(10, 10))
    rt.write_int(0x94A2A0, 2)
    rt.write_int(0x949830, 10)
    rt.write_int(0x946F44 + 1436 * OWNER, 100)
    rt.write_int(0x9A4B74 + 48 * 6, 12)
    rt.write(BASE, struct.pack("<hhBBB", 8, 8, OWNER, OWNER, 9))
    rt.write(BASE + BASE_STRIDE, struct.pack("<hhBBB", 0, 0, OWNER, OWNER, 2))
    set_facilities(rt, BASE + BASE_STRIDE, 1)
    rt.write_int(BASE + 0x40, 4)
    rt.write_int(BASE + 0x44, -6)
    rt.write_int(BASE + 0x50, -6)
    rt.write_int(BASE + 196, 32)
    rt.write_int(BASE + 120, (1 << 21) - 1)
    tiles = bytearray(16 * 8 * 44)
    for i in range(128):
        p = i * 44
        tiles[p], tiles[p + 2], tiles[p + 7] = 0x60, 15, 0xFF
        struct.pack_into("<I", tiles, p + 8, 0x1000000 | 4)
    for i in (0, 8 * 8 + 4):
        p = i * 44
        tiles[p + 2], tiles[p + 7] = OWNER, OWNER
        struct.pack_into("<I", tiles, p + 8, 1)
    rt.write(MAP, bytes(tiles))
    designs = bytearray(52 * len(KINDS))
    for i, name in enumerate(KINDS):
        p = 52 * i
        struct.pack_into("<I", designs, p + 32, {"clean_infantry": 0x10000,
                                               "police_infantry": 0x400000}.get(name, 0))
        designs[p + 36] = int(name == "aircraft")
        designs[p + 42] = 0 if name == "aircraft" else 2
    rt.write(PROTOTYPES, bytes(designs))
    rt.write_int(0x94A379, 0)
    rt.write_int(0x94A379 + 144, 2)
    rt.write_int(0x94AE68, 1)
    rt.write(0x90E904, bytes(16))
    rt.write(0x90E93C, bytes(16))

    def confirm(_this, args):
        # The single-player human switch confirmation asks "UPHEAVAL".
        label = rt.read(args[1], 32).split(b"\x00")[0]
        if label != b"UPHEAVAL":
            raise ProbeError(f"unexpected policy dialog {label!r}")
        return 1

    rt.add_stub(0x48C0A0, confirm, argument_count=5, callee_pops=False)
    # UI refresh at the end of the original single-player energy transfer.
    def refresh(_this, args):
        sp = rt._emu.reg_read(rt._regs.UC_X86_REG_ESP)
        if args != (1,) or rt.read_int(sp) != 0x539504:
            raise ProbeError("unexpected screen refresh caller")
        return 0

    rt.add_stub(0x514880, refresh, argument_count=1, callee_pops=True)

    def checkpoint(emu, pc, _size, _context):
        if pc == 0x4AEF4C:
            stage(rt, "switch_quote", cost=emu.reg_read(rt._regs.UC_X86_REG_EDI),
                  treasury=rt.read_int(TREASURY))
        elif pc == 0x4AF0CA:
            stage(rt, "switch_payment", treasury=rt.read_int(TREASURY),
                  ledger=rt.read_int(LEDGER), pending_models=read_words(rt, PENDING, 4))
        elif pc == ENERGY_SPLIT:
            energy(rt, "energy_split")
        elif pc == ENERGY_FACILITIES:
            energy(rt, "energy_facilities")

    for pc in (0x4AEF4C, 0x4AF0CA, ENERGY_SPLIT, ENERGY_FACILITIES):
        rt._emu.hook_add(rt._uc.UC_HOOK_CODE, checkpoint, begin=pc, end=pc)


def observe(rt, d):
    rt.checkpoints = []
    rt.write(SOCIAL_WINDOW + 0xCF8, words(*d["models"]))
    rt.write_int(0x96C9E8 + OFFSET, d["difficulty"])
    rt.write_int(0x9A64C4, d["difficulty"])
    opening_credits = 2000 if d["payment"] == "full" else 120
    rt.write_int(TREASURY, opening_credits)
    rt.write_int(0x93A958, opening_credits)
    rt.write_int(BASE + 0xB8, d["intake"])
    rt.write_int(BASE + 0xC8, d["intake"])
    rt.write(0x96CD04 + OFFSET, words(d["psych_tenths"], 3))
    set_facilities(rt, BASE, *FACILITIES[d["facilities"]])
    n = len(d["units"])
    rt.write_int(0x9A64C8, n)
    rt.write_int(MAP + (8 * 8 + 4) * 44 + 8, 3 if n else 1)
    for i, kind in enumerate(d["units"]):
        record = bytearray(52)
        struct.pack_into("<hh", record, 0, 8, 8)
        struct.pack_into("<h", record, 10, KINDS.index(kind))
        record[14] = OWNER
        struct.pack_into("<hhh", record, 46, 0, i + 1 if i + 1 < n else -1, i - 1)
        rt.write(VEHICLES + i * 52, bytes(record))

    rt.segment(0x4AEF10, (0x4AF0FB,), registers={"ECX": SOCIAL_WINDOW})
    stage(rt, "policy_ratings", ratings=read_words(rt, RATINGS, 11),
          current_models=read_words(rt, PENDING + 16, 4))
    # The window frame is separate from the policy dialog. Within the
    # hurry dialog, confirmation consumes the actual quote and its stack locals.
    rt.write_int(FRAME - 0x20, HURRY_WINDOW)
    rt.segment(0x418F4D, (0x41904B,), registers={"EDI": 0})
    quote = rt._emu.reg_read(rt._regs.UC_X86_REG_EDI)
    stage(rt, "hurry_quote", cost=quote, target=rt.read_int(FRAME - 0x24),
          minerals=rt.read_int(BASE + 0x40), treasury=rt.read_int(TREASURY))
    if quote <= 0 or (d["payment"] == "full" and quote > rt.read_int(TREASURY)):
        raise ProbeError("fixture cannot confirm the original hurry quote")
    if d["payment"] == "full":
        payment_entry = 0x4196CF
    else:
        if d["payment"] > quote:
            raise ProbeError("partial request exceeds original quote")
        rt.write_int(0x9BB598, d["payment"])
        payment_entry = 0x419673
    rt.segment(payment_entry, (0x419743,), registers={"ESI": OFFSET})
    stage(rt, "hurry_payment", treasury=rt.read_int(TREASURY), minerals=rt.read_int(BASE + 0x40),
          partial=bool(rt.read_int(BASE + 0x30) & 0x40000000))
    rt.segment(0x4EB560, (ENERGY_FINAL,))
    energy(rt, "energy_final")
    rt.cdecl(0x4E9550)
    stage(rt, "support", eligible=rt.read_int(0x90E8FC), charged=rt.read_int(0x90EA08),
          upkeep=rt.read_int(0x90E91C), pacifism=rt.read_int(0x90E980),
          unit_flags=[rt.read_int(VEHICLES + 52 * i + 4) for i in range(n)])
    rt.segment(0x4E934C, (0x4E9544,))
    stage(rt, "radius_scan", terraform_weight=rt.read_int(BASE + 72))
    rt.cdecl(0x4E9CB0)
    stage(rt, "minerals", intake=rt.read_int(BASE + 196), consumption=rt.read_int(BASE + 244),
          inefficiency=rt.read_int(BASE + 228), surplus=rt.read_int(BASE + 212),
          final_surplus=rt.read_int(BASE + 152), eco_damage=rt.read_int(BASE + 72))
    rt.cdecl(0x4EA540)
    stage(rt, "psych", spending=rt.read_int(BASE + 260), rows=[
        [rt.read_int(addr + 4 * i) for addr in PSYCH_ROWS] for i in range(5)],
        final=read_words(rt, BASE + 280, 3))
    return {"checkpoints": rt.checkpoints}


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize))
