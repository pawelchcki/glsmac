"""Measure economic spoils and base state at capture's technology decision."""

import struct

from original import _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import ProbeError, STACK_BASE, STACK_SIZE
from .runtime import BASE, BASE_STRIDE, FACILITIES, FACTION_STRIDE, FRAME, run, set_facilities


ALGORITHM = "base_lifecycle.capture.v1"
CAPTURE_BASE = 0x50C510
STEAL_ENERGY = 0x50C4B0
PICK_TECH = 0x5BEB70
AFTER_TECH = 0x50DA86
PROJECTS = 0x9A6514
BASE_COUNT = 0x9A64CC
CREDITS = 0x96CC00
BASES_OWNED = 0x96DA3C
MARKET_DEADLINE = 0x96EA5C
MARKET_RESERVE = 0x96EA60
RESEARCH = 0x96CDA8
WINNER, DEFENDER, VIEWER = 1, 2, 3
TURN = 50
# Separate the dialog's large temporary stack from the map, TLS and descriptors.
FIXTURES = STACK_BASE - 0x40000
EXTENDED_STACK = FIXTURES + 0x10000
MAP = FIXTURES + 0x1000
CRT_THREAD = FIXTURES
TECH_ACHIEVED = 0x5BB000
AFTER_OWNERSHIP_WRITE = 0x5BB47C
SOLE_TECH = 77
OBJECTIVES = ("none", "marked_base", "all_bases", "project_bases")
INTS = {"population": (1, 127), "defender_credits": (-100, 9999999),
        "captor_credits": (0, 100000), "market_reserve": (0, 10000),
        "market_deadline": (0, 100), "rng_seed": (0, 0xFFFFFFFF),
        "defender_only_techs": (0, 32), "shared_techs": (0, 32)}
BOOLS = ("probe", "recapture", "visible", "protected_home", "host_project",
         "spoils_of_war", "faction_techsteal", "follow_acquisition")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown capture contract")
    data = case["input"]
    _fields(data, {*INTS, *BOOLS, "facilities", "other_base_pops", "objective"})
    for key, bounds in INTS.items():
        _integer(data[key], *bounds, key)
    for key in BOOLS:
        if type(data[key]) is not bool:
            raise ProtocolError(f"{key} must be boolean")
    if data["objective"] not in OBJECTIVES:
        raise ProtocolError("unknown objective setting")
    facilities = data["facilities"]
    if not isinstance(facilities, list) or len(facilities) > 41:
        raise ProtocolError("expected facility IDs from 1 to 41")
    for value in facilities:
        _integer(value, 1, 41, "facility ID")
    if facilities != sorted(set(facilities)):
        raise ProtocolError("facility IDs must be strictly increasing")
    pops = data["other_base_pops"]
    if not isinstance(pops, list) or len(pops) > 2:
        raise ProtocolError("expected up to two other defender bases")
    for value in pops:
        _integer(value, 1, 127, "other base population")
    if data["follow_acquisition"] and (data["defender_only_techs"] > 1 or
                                       not (data["spoils_of_war"] or data["faction_techsteal"])):
        raise ProtocolError("acquisition requires theft enabled and at most one eligible technology")
    return data


def dialog_stack(rt):
    # PickTech::pick allocates four popup objects even for an AI winner.
    emu, regs = rt._emu, rt._regs
    emu.mem_map(FIXTURES, STACK_BASE - FIXTURES, rt._uc.UC_PROT_READ | rt._uc.UC_PROT_WRITE)
    rt._regions = tuple(emu.mem_regions())  # include the fixture and stack in every snapshot
    gdt, teb = FIXTURES + 0x8000, FIXTURES + 0x9000

    def segment_descriptor(base, access):
        return struct.pack("<HHBBBB", 65535, base & 65535, base >> 16 & 255, access, 0xCF, base >> 24)

    rt.write(gdt, bytes(8) + segment_descriptor(0, 0x9B) + segment_descriptor(0, 0x93)
             + segment_descriptor(teb, 0x93))
    emu.reg_write(regs.UC_X86_REG_GDTR, (0, gdt, 31, 0))
    for reg, selector in (("CS", 8), ("DS", 16), ("ES", 16), ("SS", 16), ("FS", 24)):
        emu.reg_write(getattr(regs, "UC_X86_REG_" + reg), selector)
    rt.write_int(teb, -1)  # empty Win32 exception registration chain at FS:[0]


def stack_service(rt, address, words, callee_pops, result):
    """Fixed external service callable from the picker's extended stack."""
    def dispatch(emu, pc, _size, _user):
        regs = rt._regs
        esp = emu.reg_read(regs.UC_X86_REG_ESP)
        if not EXTENDED_STACK <= esp <= STACK_BASE + STACK_SIZE - 4 * (words + 1):
            raise ProbeError(f"capture service at {pc:#x} received invalid stack")
        target = rt.read_int(esp)
        if not rt._has_access(target, 1, rt._uc.UC_PROT_EXEC):
            raise ProbeError(f"capture service at {pc:#x} received invalid return address")
        emu.reg_write(regs.UC_X86_REG_EAX, result)
        emu.reg_write(regs.UC_X86_REG_ESP, esp + (4 * (words + 1) if callee_pops else 4))
        emu.reg_write(regs.UC_X86_REG_EIP, target)

    rt._emu.hook_add(rt._uc.UC_HOOK_CODE, dispatch, begin=address, end=address)


def initialize(rt):
    dialog_stack(rt)
    # All presentation calls below have unused results on the traced paths.
    for address, arguments, callee_pops in (
        (0x47A890, 4, True),  # NetMsg::pop
        (0x48C0A0, 5, False),  # popp
        (0x46B190, 1, False),  # draw_map
        (0x5D5A70, 0, True),   # GraphicWin::redraw
        (0x46AF90, 4, False),  # draw_tile_fixup
        (0x41A620, 1, True),   # BaseWin::base_killed
    ):
        rt.add_stub(address, lambda ecx, args: 0, argument_count=arguments, callee_pops=callee_pops)
    stack_service(rt, 0x6491C3, 0, False, CRT_THREAD)  # CRT thread structure
    stack_service(rt, 0x5FD370, 0, False, 0)  # flush_timer
    stack_service(rt, 0x406380, 6, True, 0)   # Popup::start
    stack_service(rt, 0x612A70, 2, True, 0)   # Dialogs::item (display the eligible choice)
    # A synthetic empty language table. Strings::get executes original instructions.
    rt.write_int(0x9B90F8, FIXTURES + 0x4000)
    rt.write_int(0x9B90DC, FIXTURES + 0x3000)
    rt.write_int(0x9B90E4, 0x100)
    for address, value in (
        (0x94A30C, MAP), (0x949870, 16), (0x949874, 8), (0x68FAF0, 8), (0x94988C, 1),
        (0x939284, VIEWER), (0x9A64E8, 1 << VIEWER), (0x9A64C8, 0), (0x93F660, 0),
        (0x9A64D4, TURN), (0x9A6488, 1), (0x689370, 0), (0x90EA30, BASE),
        (0x9BBFF8, 0), (0x7F685C, FIXTURES + 0x80),  # empty graphics list
    ):
        rt.write_int(address, value)
    rt.write(PROJECTS, b"\xff" * 256)
    # The AI may requeue production at a relocated HQ. No buildable facility definitions.
    for item in range(1, 134):
        rt.write_int(0x9A4B7C + 48 * item, -2)
    for tech in range(88):
        rt.write(0x94F37C + 44 * tech, struct.pack("<ii", -1, -1))


def base_fixture(rt, index, coordinates, owner, population, visible):
    address = BASE + index * BASE_STRIDE
    x, y = coordinates
    rt.write(address, bytes(BASE_STRIDE))
    rt.write(address, struct.pack("<hhBBB", x, y, owner, owner, population))
    rt.write(address + 10, bytes([1 << owner | (1 << VIEWER if visible else 0)]))
    rt.write_int(address + 0x50, -69)  # Stockpile Energy, no unit in production
    tile = MAP + 44 * (8 * y + x // 2)
    rt.write(tile + 3, bytes([1]))
    rt.write_int(tile + 8, 1)


def observe(rt, data):
    extras = data["other_base_pops"]
    base_fixture(rt, 0, (6, 4), DEFENDER, data["population"], data["visible"])
    rt.write(BASE + 5, bytes([WINNER if data["recapture"] else DEFENDER]))
    rt.write(BASE + 7, bytes([9, 3]))
    rt.write_int(BASE + 0x30, 0x40000 if data["protected_home"] else 0)
    rt.write_int(BASE + 0x34, 0x8000 if data["objective"] == "marked_base" else 0)
    set_facilities(rt, BASE, *data["facilities"])
    for slot, pop in enumerate(extras, 1):
        base_fixture(rt, slot, ((2, 2), (10, 4))[slot - 1], DEFENDER, pop, True)
    winner_slot = len(extras) + 1
    base_fixture(rt, winner_slot, (12, 2), WINNER, 8, True)
    set_facilities(rt, BASE + winner_slot * BASE_STRIDE, 1)

    defender = DEFENDER * FACTION_STRIDE
    winner = WINNER * FACTION_STRIDE
    objective_rules = {"none": 0, "marked_base": 0, "all_bases": 0x20000000,
                       "project_bases": 0x40000000}
    for address, value in (
        (BASE_COUNT, winner_slot + 1), (PROJECTS, 0 if data["host_project"] else -1),
        (PROJECTS + 3 * 4, winner_slot),  # Merchant Exchange, distant captor base
        (CREDITS + defender, data["defender_credits"]), (CREDITS + winner, data["captor_credits"]),
        (MARKET_DEADLINE + defender, data["market_deadline"]),
        (MARKET_RESERVE + defender, data["market_reserve"]),
        (BASES_OWNED + defender, len(extras) + 1), (BASES_OWNED + winner, 1),
        (0x96DA48 + defender, data["population"] + sum(extras)), (0x96DA48 + winner, 8),
        (0x9A649C, objective_rules[data["objective"]] | (0x4000 if data["spoils_of_war"] else 0)),
        (0x946F58 + WINNER * 1436, 0x10 if data["faction_techsteal"] else 0),
        (0x96CD3C + winner, 2 * data["shared_techs"]), (RESEARCH + winner, 13),
    ):
        rt.write_int(address, value)
    rt.write(0x96DB5C + defender + 1, bytes([len(extras) + 1]))
    rt.write(0x96DB5C + winner + 1, b"\x01")
    rt.write(CRT_THREAD + 20, struct.pack("<I", data["rng_seed"]))
    owners = bytearray(89)
    shared, extra = data["shared_techs"], data["defender_only_techs"]
    owners[:shared] = bytes([1 << WINNER | 1 << DEFENDER]) * shared
    if data["follow_acquisition"]:
        owners[SOLE_TECH] = 1 << DEFENDER if extra else 0
    else:
        owners[shared:shared + extra] = bytes([1 << DEFENDER]) * extra
    rt.write(0x9A6670, bytes(owners))

    quote = rt.cdecl(STEAL_ENERGY, 0)
    # Enter the cdecl function at its first instruction with the three real arguments.
    rt.write(FRAME - 256 + 4, struct.pack("<3I", 0, WINNER, int(data["probe"])))
    acquisition = None
    if data["follow_acquisition"]:
        calls = {}
        def arguments(emu, pc, _size, _user):
            esp = emu.reg_read(rt._regs.UC_X86_REG_ESP)
            calls[pc] = struct.unpack("<3i", rt.read(esp + 4, 12))
        hooks = [rt._emu.hook_add(rt._uc.UC_HOOK_CODE, arguments, begin=pc, end=pc)
                 for pc in (PICK_TECH, TECH_ACHIEVED)]
        try:
            stop = rt.segment(CAPTURE_BASE, (AFTER_TECH, AFTER_OWNERSHIP_WRITE), instruction_limit=2_000_000)
        finally:
            for hook in hooks:
                rt._emu.hook_del(hook)
        if set(calls) != {PICK_TECH, TECH_ACHIEVED}:
            raise ProbeError("missed technology award call")
        captor, selected, source = calls[TECH_ACHIEVED]
        acquisition = dict(captor=captor, source=source, selected=selected,
                           tech_77_owners=rt.read(0x9A6670 + SOLE_TECH, 1)[0],
                           tech_77_source=rt.read(0x96CD4C + winner + SOLE_TECH, 1)[0])
    else:
        stop = rt.segment(CAPTURE_BASE, (AFTER_TECH, PICK_TECH), instruction_limit=1_000_000)
    count = rt.read_int(BASE_COUNT)
    if not 1 <= count <= winner_slot + 1:
        raise ProbeError(f"invalid post-capture base count {count}")
    bases = []
    for slot in range(count):
        address = BASE + BASE_STRIDE * slot
        x, y, owner, former, pop, assimilation, staple = struct.unpack("<hh5B", rt.read(address, 9))
        bits = int.from_bytes(rt.read(address + FACILITIES, 12), "little")
        bases.append(dict(x=x, y=y, owner=owner, former_owner=former, population=pop,
                          assimilation_turns=assimilation, nerve_staple_turns=staple,
                          facilities=[i for i in range(1, 42) if bits & 1 << i]))
    picker = None
    if acquisition is not None:
        captor, mode, source = calls[PICK_TECH]
        picker = dict(captor=captor, mode=mode, source=source)
    elif stop == PICK_TECH:
        stack = rt._emu.reg_read(rt._regs.UC_X86_REG_ESP)
        captor, mode, source = struct.unpack("<3i", rt.read(stack + 4, 12))
        picker = dict(captor=captor, mode=mode, source=source)
    return dict(energy_quote=quote, defender_credits=rt.read_int(CREDITS + defender),
                captor_credits=rt.read_int(CREDITS + winner),
                market_reserve=rt.read_int(MARKET_RESERVE + defender),
                market_deadline=rt.read_int(MARKET_DEADLINE + defender),
                captor_bases=rt.read_int(BASES_OWNED + winner),
                defender_bases=rt.read_int(BASES_OWNED + defender), bases=bases,
                genome_project_base=rt.read_int(PROJECTS),
                merchant_exchange_base=rt.read_int(PROJECTS + 12),
                captor_research=rt.read_int(RESEARCH + winner), tech_picker=picker, acquisition=acquisition)


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize))
