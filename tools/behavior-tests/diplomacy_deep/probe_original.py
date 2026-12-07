"""Observe the SMAX probe controller at its modal, refusal and theft-scan boundaries."""

import struct

from base_lifecycle.runtime import FRAME, run
from original import FACTION_STRIDE, TECH_OWNERS, TECH_STRIDE, TECH_TABLE, _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import ProbeError


ALGORITHM = "probe.field_quote_base_actions_and_theft_scan.v1"
ENTRY = 0x0059F120
MODAL = 0x00602600
MESSAGE = 0x0047A890
CLOSE = 0x00404900
AFTER_THEFT_SCAN = 0x005A00B2
VEHICLES = 0x00952828
PROTOTYPES = 0x009AB868
BASES = 0x0097D040
FACTION_RULE_STRIDE = 0x59C
MAP = 0x00700000
CRT_THREAD = 0x0070C000
PUBLISHED_NUMBERS = 0x009BB598
PUBLISHED_STRINGS = 0x009BB5E8
TECH_COUNT = 89
TARGET_KINDS = ("ordinary", "air", "native_weapon", "spore_launcher")
PLANS = {"combat": 1, "colony": 8, "terraform": 9}
FIELD_FLAGS = ("flat_map", "punishment_sphere", "net_hack", "immune", "encrypted",
               "air_superiority", "enhanced", "stacked", "hunter_seeker")
MENU_FLAGS = ("headquarters", "infiltrated", "steal_enabled", "expansion")
TECH_FIELDS = {"id", "owners", "prerequisites", "gene_warfare"}


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported probe action contract")
    data = case["input"]
    mode = data.get("mode") if isinstance(data, dict) else None
    common = {"mode", "actor", "target"}
    if mode == "field":
        _fields(data, common | set(FIELD_FLAGS) | {
            "hq", "target_credits", "actor_credits", "target_probe", "plan",
            "prototype_cost", "target_kind", "cost_percent",
        })
        for key, low, high in (("actor_credits", 0, 100000), ("target_credits", 0, 8192),
                               ("target_probe", -6, 9), ("prototype_cost", 1, 255),
                               ("cost_percent", 0, 200)):
            _integer(data[key], low, high, key)
        if data["plan"] not in tuple(PLANS) or data["target_kind"] not in TARGET_KINDS:
            raise ProtocolError("unknown unit plan or target kind")
        if data["hq"] is not None:
            hq = data["hq"]
            if not isinstance(hq, list) or len(hq) != 2:
                raise ProtocolError("expected an HQ coordinate pair or null")
            _integer(hq[0], 0, 63, "hq x")
            _integer(hq[1], 0, 31, "hq y")
            if (hq[0] + hq[1]) % 2:
                raise ProtocolError("HQ coordinate parity mismatch")
        flags = FIELD_FLAGS
    elif mode in ("base_menu", "theft_scan"):
        if mode == "base_menu":
            _fields(data, common | set(MENU_FLAGS) | {"technologies", "captive_slot"})
            _integer(data["captive_slot"], -1, 6, "captive slot")
            flags = MENU_FLAGS
        else:
            _fields(data, common | {"technologies", "rng_seed"})
            _integer(data["rng_seed"], 0, 0xFFFFFFFF, "CRT RNG seed")
            flags = ()
        rows = data["technologies"]
        if not isinstance(rows, list) or len(rows) > TECH_COUNT:
            raise ProtocolError("expected up to 89 technology rows")
        seen = set()
        for row in rows:
            _fields(row, TECH_FIELDS)
            _integer(row["id"], 0, 88, "tech id")
            _integer(row["owners"], 0, 255, "tech owners")
            if row["id"] in seen or type(row["gene_warfare"]) is not bool:
                raise ProtocolError("expected distinct technology IDs and a boolean gene flag")
            seen.add(row["id"])
            prereqs = row["prerequisites"]
            if not isinstance(prereqs, list) or len(prereqs) != 2:
                raise ProtocolError("expected two prerequisites")
            for value in prereqs:
                _integer(value, -2, 88, "prerequisite")
    else:
        raise ProtocolError("unknown probe fixture mode")

    for key in flags:
        if type(data[key]) is not bool:
            raise ProtocolError(f"{key} must be a boolean")
    _integer(data["actor"], 1, 7, "actor")
    _integer(data["target"], 1, 7, "target")
    if data["actor"] == data["target"]:
        raise ProtocolError("the two factions must differ")
    return data


def string(rt, address, limit):
    block = rt.read(address, limit)
    if b"\0" not in block:
        raise ProbeError("unterminated published string")
    return block.split(b"\0", 1)[0].decode("ascii")


def initialize(rt):
    # The original enters its Windows exception frame before allocating the popup.
    # Only the prologue may touch the four-byte exception-chain head at FS:[0].
    uc = rt._uc
    rt._emu.mem_map(0, 4096, uc.UC_PROT_READ | uc.UC_PROT_WRITE)

    def check_seh(emu, _access, address, size, _value, _data):
        pc = emu.reg_read(rt._regs.UC_X86_REG_EIP)
        if address or size != 4 or pc not in (0x0059F123, 0x0059F136):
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
        (0x004048A0, lambda this, _args: this, 0, True),  # construct blank popup
        (0x00406380, popup, 6, True),
        (0x005E2480, lambda _this, _args: 1, 3, False),  # optional icon unavailable
        (0x005BECA0, zero, 2, False),  # script section open succeeds
        (0x005FD570, zero, 0, False),  # consume one line of headless menu text
        (0x00612A70, item, 2, True),
        (0x006491C3, lambda _this, _args: CRT_THREAD, 0, False),  # CRT TLS accessor
    ):
        rt.add_stub(address, callback, argument_count=count, callee_pops=pops)


def configure(rt, data):
    actor, target = data["actor"], data["target"]
    field = data["mode"] == "field"
    # Synthetic local single-player world. Both units stand on adjacent land.
    for address, value in ((0x00939284, actor), (0x009A64E8, 1 << actor),
                           (0x0093E904, int(data["mode"] != "theft_scan")),
                           (0x0093F660, 0), (0x00949870, 64), (0x00949874, 32),
                           (0x0068FAF0, 32), (0x0094A30C, MAP), (0x009A6550, -1),
                           (0x009A658C, -1), (0x009A659C, -1)):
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
    rt.write(BASES, bytes(308 * 3))
    rt.write(BASES, struct.pack("<hhBB", 4, 2, target, target))
    rt.write_int(0x009A64CC, 1)
    if field:
        configure_field(rt, data)
    else:
        rt.write_int(0x009A6488, int(data.get("expansion", True)))
        rt.write_int(0x00949834, int(data.get("steal_enabled", True)))
        rt.write_int(0x0096C9F8 + actor * FACTION_STRIDE + 4 * target,
                     0x1000 if data.get("infiltrated") else 0)
        rt.write(BASES + 140, bytes([2 if data.get("headquarters") else 0]))
        if data.get("captive_slot", -1) >= 0:
            rt.write_int(0x0094CD60 + target * 1268 + data["captive_slot"] * 56, 1)
        for row in data["technologies"]:
            address = TECH_TABLE + row["id"] * TECH_STRIDE
            rt.write_int(address, 0x10 if row["gene_warfare"] else 0)
            rt.write(address + 36, struct.pack("<ii", *row["prerequisites"]))
            rt.write(TECH_OWNERS + row["id"], bytes([row["owners"]]))
        rt.write(CRT_THREAD + 20, struct.pack("<I", data.get("rng_seed", 0)))


def configure_field(rt, data):
    actor, target = data["actor"], data["target"]
    rt.write_int(0x0094988C, int(data["flat_map"]))
    rt.write_int(0x009A6488, 1)
    rt.write_int(0x009A64CC, 3)
    rt.write_int(0x009A64C8, 2 + int(data["stacked"]))
    rt.write(BASES, struct.pack("<hh", 8, 4))
    rt.write(BASES + 308, struct.pack("<hhBB", 12, 4, target, target))
    rt.write(BASES + 616, struct.pack("<hhBB", 2, 4, actor, actor))
    rt.write_int(0x009B90DC, CRT_THREAD + 128)  # synthetic string pool base
    rt.write(CRT_THREAD + 128, b"Air superiority\0")
    rt.write_int(0x009AB538 + 5 * 28, CRT_THREAD + 128)
    if data["hq"] is not None:
        rt.write(BASES + 308, struct.pack("<hh", *data["hq"]))
        rt.write(BASES + 308 + 140, b"\x02")
    if data["punishment_sphere"]:
        rt.write(BASES + 142, b"\x80")
    rt.write_int(0x009A6550, 0 if data["hunter_seeker"] else -1)
    rt.write_int(0x009A659C, 2 if data["net_hack"] else -1)
    rt.write_int(0x0096CC00 + actor * FACTION_STRIDE, data["actor_credits"])
    rt.write_int(0x0096CC00 + target * FACTION_STRIDE, data["target_credits"])
    rt.write_int(0x0096CC78 + target * FACTION_STRIDE, data["target_probe"])
    rt.write_int(0x00946F58 + target * FACTION_RULE_STRIDE, 0x800 if data["immune"] else 0)
    rules = actor * FACTION_RULE_STRIDE
    rt.write_int(0x00946F5C + rules, 1)
    rt.write_int(0x00946F60 + rules, 16)
    rt.write_int(0x00946F80 + rules, data["cost_percent"])

    kind = data["target_kind"]
    prototype = 15 if kind == "spore_launcher" else 2
    unit = PROTOTYPES + prototype * 52
    rt.write(unit, bytes(52))
    rt.write_int(unit + 32, 0x1000 if data["encrypted"] else 0)
    rt.write(unit + 36, bytes([1, 1]))
    rt.write(unit + 41, bytes([data["prototype_cost"], PLANS[data["plan"]]]))
    rt.write(0x0094A379 + 144, bytes([2 if kind == "air" else 0]))
    rt.write(0x0094AE68 + 16, bytes([255 if kind == "native_weapon" else 1]))
    rt.write_int(PROTOTYPES + 52 + 32, (0x20 if data["air_superiority"] else 0)
                 | (0x10000000 if data["enhanced"] else 0))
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
        frame = rt._emu.reg_read(rt._regs.UC_X86_REG_EBP)
        return {"candidate_id": rt.read_int(frame - 0x38),
                "candidates_rejected": rt.read_int(frame - 0x1C),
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


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize=initialize))
