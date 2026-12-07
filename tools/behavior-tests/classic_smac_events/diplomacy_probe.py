"""Classic SMAC probe fixture and observation boundaries."""

import struct

from base_lifecycle.runtime import FRAME
from classic_smac.core import FACTION_STRIDE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE
from unicorn_runtime import ProbeError


ALGORITHM = "probe.field_quote_base_actions_and_theft_scan.v1"
ENTRY = 0x5B6F40
MODAL = 0x61B9D0
MESSAGE = 0x4879D0
CLOSE = 0x4082D0
AFTER_THEFT_SCAN = 0x5B7E18
VEHICLES = 0x9951B0
PROTOTYPES = 0x9B01E8
BASES = 0x96F1B0
FACTION_RULE_STRIDE = 0x59C
MAP = 0x00F00000
CRT_THREAD = MAP + 0xC000
PUBLISHED_NUMBERS = 0x9C39A4
PUBLISHED_STRINGS = 0x9C39F4
TECH_COUNT = 89
PLANS = {"combat": 1, "colony": 8, "terraform": 9}


def string(rt, address, limit):
    block = rt.read(address, limit)
    if b"\0" not in block:
        raise ProbeError("unterminated published string")
    return block.split(b"\0", 1)[0].decode("ascii")


def initialize(rt):
    # The original enters its Windows exception frame before allocating the popup.
    # Only the prologue may touch the four-byte exception-chain head at FS:[0].
    uc = rt._uc
    rt._emu.mem_map(MAP, 0xD000, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
    rt._regions = tuple(rt._emu.mem_regions())
    rt._emu.mem_map(0, 4096, uc.UC_PROT_READ | uc.UC_PROT_WRITE)

    def check_seh(emu, _access, address, size, _value, _data):
        pc = emu.reg_read(rt._regs.UC_X86_REG_EIP)
        if address or size != 4 or pc not in (0x5B6F42, 0x5B6F53):
            raise ProbeError(f"unexpected low-memory access at {pc:#x}")

    rt._emu.hook_add(uc.UC_HOOK_MEM_READ | uc.UC_HOOK_MEM_WRITE, check_seh, begin=0, end=4095)
    rt.dialog_sections = []
    rt.action_ids = []

    def popup(_this, args):
        rt.dialog_sections.append(string(rt, args[1], 40))
        return 0

    def item(_this, args):
        rt.action_ids.append(args[1])
        return 0

    def zero(_this, _args):
        return 0

    for address, callback, count, pops in (
        (0x408270, lambda this, _args: this, 0, True),  # construct blank popup
        (0x61AFA0, popup, 6, True),
        (0x5FB280, lambda _this, _args: 1, 3, False),  # optional icon unavailable
        (0x5D61E0, zero, 2, False),  # script section open succeeds
        (0x616690, zero, 0, False),  # consume one line of headless menu text
        (0x620600, item, 2, True),
        (0x665681, lambda _this, _args: CRT_THREAD, 0, False),  # CRT TLS accessor
    ):
        rt.add_stub(address, callback, argument_count=count, callee_pops=pops)


def configure(rt, data):
    actor, target = data["actor"], data["target"]
    field = data["mode"] == "field"
    # Synthetic local single-player world. Both units stand on adjacent land.
    for address, value in ((0x9430D4, actor), (0x959FF0, 1 << actor),
                           (0x94929C, int(data["mode"] != "theft_scan")),
                           (0x949308, 0), (0x9B8AF8, 64), (0x9B8AFC, 32),
                           (0x6AEF44, 32), (0x9B9594, MAP), (0x95A058, -1),
                           (0x95A094, -1)):
        rt.write_int(address, value)
    rt.write(MAP + (2 * 32 + 1) * 44, b"\x60")
    rt.write(MAP + (2 * 32 + 2) * 44, b"\x60")
    rt.write(VEHICLES, bytes(52 * 3))
    rt.write(VEHICLES, struct.pack("<hh", 2, 2))
    rt.write(VEHICLES + 10, struct.pack("<h", 1))
    rt.write(VEHICLES + 14, bytes([actor]))
    rt.write(VEHICLES + 36, bytes([4]))
    rt.write(VEHICLES + 44, bytes([1 if data["mode"] == "theft_scan" else 0]))
    rt.write(VEHICLES + 46, struct.pack("<hhh", -1, -1, -1))
    rt.write(PROTOTYPES + 52, bytes(52))
    rt.write(PROTOTYPES + 52 + 42, bytes([11]))  # probe team plan
    rt.write(TECH_TABLE, bytes(TECH_STRIDE * TECH_COUNT))
    rt.write(TECH_OWNERS, bytes(TECH_COUNT))
    rt.write(BASES, bytes(304 * 3))
    rt.write(BASES, struct.pack("<hhBB", 4, 2, target, target))
    rt.write_int(0x959FD4, 1)
    if field:
        configure_field(rt, data)
    else:
        rt.write_int(0x9BA524, int(data.get("steal_enabled", True)))
        rt.write_int(0x95D1C0 + actor * FACTION_STRIDE + 4 * target,
                     0x1000 if data.get("infiltrated") else 0)
        rt.write(BASES + 140, bytes([2 if data.get("headquarters") else 0]))
        for row in data["technologies"]:
            address = TECH_TABLE + row["id"] * TECH_STRIDE
            rt.write_int(address, 0x10 if row["gene_warfare"] else 0)
            rt.write(address + 36, struct.pack("<ii", *row["prerequisites"]))
            rt.write(TECH_OWNERS + row["id"], bytes([row["owners"]]))
        rt.write(CRT_THREAD + 20, struct.pack("<I", data.get("rng_seed", 0)))


def configure_field(rt, data):
    actor, target = data["actor"], data["target"]
    rt.write_int(0x9B8B14, int(data["flat_map"]))
    rt.write_int(0x959FD4, 3)
    rt.write_int(0x959FD0, 2 + int(data["stacked"]))
    rt.write(BASES, struct.pack("<hh", 8, 4))
    rt.write(BASES + 304, struct.pack("<hhBB", 12, 4, target, target))
    rt.write(BASES + 608, struct.pack("<hhBB", 2, 4, actor, actor))
    rt.write_int(0x9C159C, CRT_THREAD + 128)  # synthetic string pool base
    rt.write(CRT_THREAD + 128, b"Air superiority\0")
    rt.write_int(0x9B6C68 + 5 * 28, CRT_THREAD + 128)
    if data["hq"] is not None:
        rt.write(BASES + 304, struct.pack("<hh", *data["hq"]))
        rt.write(BASES + 304 + 140, b"\x02")
    if data["punishment_sphere"]:
        rt.write(BASES + 142, b"\x80")
    rt.write_int(0x95A058, 0 if data["hunter_seeker"] else -1)
    rt.write_int(0x95D3C8 + actor * FACTION_STRIDE, data["actor_credits"])
    rt.write_int(0x95D3C8 + target * FACTION_STRIDE, data["target_credits"])
    rt.write_int(0x95D440 + target * FACTION_STRIDE, data["target_probe"])
    rt.write_int(0x95A9D0 + target * FACTION_RULE_STRIDE, 0x800 if data["immune"] else 0)

    kind = data["target_kind"]
    prototype = 15 if kind == "spore_launcher" else 2
    unit = PROTOTYPES + prototype * 52
    rt.write(unit, bytes(52))
    rt.write_int(unit + 32, 0x1000 if data["encrypted"] else 0)
    rt.write(unit + 36, bytes([1, 1]))
    rt.write(unit + 41, bytes([data["prototype_cost"], PLANS[data["plan"]]]))
    rt.write(0x9B7141 + 144, bytes([2 if kind == "air" else 0]))
    rt.write(0x9B6FB0 + 16, bytes([255 if kind == "native_weapon" else 1]))
    rt.write_int(PROTOTYPES + 52 + 32, 0x20 if data["air_superiority"] else 0)
    rt.write(VEHICLES + 52, struct.pack("<hh", 4, 2))
    rt.write(VEHICLES + 52 + 10, struct.pack("<h", prototype))
    rt.write(VEHICLES + 52 + 14, bytes([target]))
    rt.write(VEHICLES + 52 + 46, struct.pack("<hhh", 0, 2 if data["stacked"] else -1, -1))
    if data["stacked"]:
        rt.write(VEHICLES + 104, rt.read(VEHICLES + 52, 52))
        rt.write(VEHICLES + 104 + 48, struct.pack("<hh", -1, 1))


def observe(rt, data):
    configure(rt, data)
    rt.dialog_sections.clear()
    rt.action_ids.clear()
    rt._emu.mem_write(0, b"\xff" * 4)
    field = data["mode"] == "field"
    # segment() supplies the return sentinel. Supply the four cdecl arguments
    # in the caller's frame, then let the original function build its own frame.
    rt.write(FRAME - 256 + 4, struct.pack("<iiii", 0, -1 if field else 0, 1 if field else -1, 1))
    stop = rt.segment(ENTRY, (MODAL, MESSAGE, CLOSE, AFTER_THEFT_SCAN), instruction_limit=60000)
    if data["mode"] == "theft_scan":
        if stop != AFTER_THEFT_SCAN:
            raise ProbeError("the theft eligibility scan did not finish")
        stack = rt._emu.reg_read(rt._regs.UC_X86_REG_ESP)
        return {"candidate_id": rt.read_int(stack + 0x20),
                "candidates_rejected": rt._emu.reg_read(rt._regs.UC_X86_REG_EBP),
                "rng_state_after": struct.unpack("<I", rt.read(CRT_THREAD + 20, 4))[0]}
    if data["mode"] == "base_menu":
        if stop != MODAL or rt.dialog_sections != ["PROBE"]:
            raise ProbeError("original did not present the base action menu")
        return {"action_ids": list(rt.action_ids), "sections": list(rt.dialog_sections)}
    if stop == MESSAGE:
        stack = rt._emu.reg_read(rt._regs.UC_X86_REG_ESP)
        return {"notice": string(rt, rt.read_int(stack + 4), 40)}
    if stop == CLOSE:
        return {"closed_before_offer": True}
    if stop != MODAL or "SUBVERT" not in rt.dialog_sections:
        raise ProbeError("original did not reach a field quote or refusal")
    quote, credits = struct.unpack("<ii", rt.read(PUBLISHED_NUMBERS, 8))
    return {"quote_credits": quote, "available_credits": credits, "sections": list(rt.dialog_sections),
            "rate_text": [string(rt, PUBLISHED_STRINGS + slot * 256, 64) for slot in (1, 2)]}
