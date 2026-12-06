"""Measure economic spoils and base state at capture's technology decision."""

import struct

from base_lifecycle.capture_original import CRT_THREAD, FIXTURES, dialog_stack, stack_service
from unicorn_runtime import ProbeError
from base_lifecycle.runtime import FACILITIES, FRAME, set_facilities
from classic_smac.tiles import BASE_TABLE as BASE, BASE_STRIDE, FACTION_STRIDE


CAPTURE_BASE = 0x520730
STEAL_ENERGY = 0x5206E0
PICK_TECH = 0x5D6080
AFTER_TECH = 0x521A8A
PROJECTS = 0x95A01C
BASE_COUNT = 0x959FD4
CREDITS = 0x95D3C8
BASES_OWNED = 0x95E200
MARKET_DEADLINE = 0x95F214
MARKET_RESERVE = 0x95F218
RESEARCH = 0x95D570
WINNER, DEFENDER, VIEWER = 1, 2, 3
TURN = 50
# Separate the dialog's large temporary stack from the map, TLS and descriptors.
MAP = FIXTURES + 0x1000
TECH_ACHIEVED = 0x5D2480
AFTER_OWNERSHIP_WRITE = 0x5D299C
SOLE_TECH = 77


def initialize(rt):
    dialog_stack(rt)
    # All presentation calls below have unused results on the traced paths.
    for address, arguments, callee_pops in (
        (0x4879D0, 4, True),  # NetMsg::pop
        (0x499B70, 5, False),  # popp
        (0x4779E0, 1, False),  # draw_map
        (0x5EE890, 0, True),   # GraphicWin::redraw
        (0x4777E0, 4, False),  # draw_tile_fixup
        (0x420820, 1, True),   # BaseWin::base_killed
    ):
        rt.add_stub(address, lambda ecx, args: 0, argument_count=arguments, callee_pops=callee_pops)
    stack_service(rt, 0x665681, 0, False, CRT_THREAD)  # CRT thread structure
    stack_service(rt, 0x616490, 0, False, 0)  # flush_timer
    stack_service(rt, 0x61AFA0, 6, True, 0)   # Popup::start
    stack_service(rt, 0x620600, 2, True, 0)   # Dialogs::item (display the eligible choice)
    # A synthetic empty language table. Strings::get executes original instructions.
    rt.write_int(0x9C15B8, FIXTURES + 0x4000)
    rt.write_int(0x9C159C, FIXTURES + 0x3000)
    rt.write_int(0x9C15A4, 0x100)
    for address, value in (
        (0x9B9594, MAP), (0x9B8AF8, 16), (0x9B8AFC, 8), (0x6AEF44, 8), (0x9B8B14, 1),
        (0x9430D4, VIEWER), (0x959FF0, 1 << VIEWER), (0x959FD0, 0), (0x949308, 0),
        (0x959FDC, TURN), (0x6AAE18, 0), (0x918720, BASE),
        (0x9C4400, 0), (0x813774, FIXTURES + 0x80),  # empty graphics list
    ):
        rt.write_int(address, value)
    rt.write(PROJECTS, b"\xff" * (4 * 33))
    # The AI may requeue production at a relocated HQ. No buildable facility definitions.
    for item in range(1, 72):
        rt.write_int(0x96E444 + 48 * item, -2)
    for tech in range(88):
        rt.write(0x9B7BCC + 44 * tech, struct.pack("<ii", -1, -1))


def base_fixture(rt, index, coordinates, owner, population, visible):
    address = BASE + index * BASE_STRIDE
    x, y = coordinates
    rt.write(address, bytes(BASE_STRIDE))
    rt.write(address, struct.pack("<hhBBB", x, y, owner, owner, population))
    rt.write(address + 10, bytes([1 << owner | (1 << VIEWER if visible else 0)]))
    rt.write_int(address + 0x50, -38)  # Stockpile Energy, no unit in production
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
        (0x95E20C + defender, data["population"] + sum(extras)), (0x95E20C + winner, 8),
        (0x959FA4, objective_rules[data["objective"]] | (0x4000 if data["spoils_of_war"] else 0)),
        (0x95D504 + winner, 2 * data["shared_techs"]), (RESEARCH + winner, 13),
    ):
        rt.write_int(address, value)
    rt.write(0x95E320 + defender + 1, bytes([len(extras) + 1]))
    rt.write(0x95E320 + winner + 1, b"\x01")
    rt.write(CRT_THREAD + 20, struct.pack("<I", data["rng_seed"]))
    owners = bytearray(89)
    shared, extra = data["shared_techs"], data["defender_only_techs"]
    owners[:shared] = bytes([1 << WINNER | 1 << DEFENDER]) * shared
    if data["follow_acquisition"]:
        owners[SOLE_TECH] = 1 << DEFENDER if extra else 0
    else:
        owners[shared:shared + extra] = bytes([1 << DEFENDER]) * extra
    rt.write(0x95A0FC, bytes(owners))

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
                           tech_77_owners=rt.read(0x95A0FC + SOLE_TECH, 1)[0],
                           tech_77_source=rt.read(0x95D514 + winner + SOLE_TECH, 1)[0])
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
                          facilities=[i for i in range(1, 34) if bits & 1 << i]))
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
