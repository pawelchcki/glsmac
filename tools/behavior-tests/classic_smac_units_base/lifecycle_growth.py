"""Observe bounded nutrient, population, happiness, stockpile and pod transitions."""

import struct

from base_lifecycle.growth_original import HOSTS
from unicorn_runtime import RETURN_ADDRESS

from base_lifecycle.runtime import FRAME, set_facilities
from classic_smac.tiles import BASE_TABLE as BASE, BASE_STRIDE, FACTION_STRIDE


OWNER = 1
SLOT = 0
PROJECTS = 0x95A01C
STATE = 0x30
STORAGE = 0x3C
GROWTH_RATE = 0x9185F0
NUTRIENTS = 0x4FF0A0
COST_FACTOR = 0x4F9D60
GROWTH = 0x5044A0
DRONES = 0x50AC50
STOCKPILE = 0x501522
POD_COST = 0x50667D

# A population of zero transfers control to base_kill. The remaining cases
# run to the original return, including post-growth yield recalculation.
GROWTH_STOPS = (RETURN_ADDRESS, 0x5045C5)
GROWTH_EVENTS = {
    0x504751: "boom_recalculation", 0x504904: "growth_recalculation",
    0x5048AD: "hab_limit_notice", 0x504986: "shortage_tile_search",
    0x5045AA: "starvation_loss", 0x5047B2: "growth_rate_floor",
}
HAPPINESS_STOPS = (0x50A23B, 0x50ADD0)
POD_STOPS = (0x5066FA, 0x5067A8)


def set_base(rt, slot, owner, population):
    address = BASE + slot * BASE_STRIDE
    rt.write(address, bytes(BASE_STRIDE))
    rt.write(address + 4, bytes((owner, owner, population)))
    rt.write_int(0x918720, address)
    rt.write_int(0x6AAE18, slot)


def initialize(rt):
    rt.write(PROJECTS, b"\xff" * (4 * 33))
    rt.write(0x959FF0, bytes((1 << OWNER, (1 << OWNER) | (1 << 2))))
    for faction in (1, 2):
        rt.write_int(0x95E200 + FACTION_STRIDE * faction, 1)
    rt.write(BASE + BASE_STRIDE + 4, bytes([2]))  # project host for rival
    # Standard map cost level, human owner, standard nutrient and hab rules.
    for address, value in ((0x9B9528, 2), (0x9BA440, 10),
                           (0x9BA42C, 2), (0x9BA45C, 7), (0x9BA460, 14),
                           (0x959FA4, 0), (0x959FC8, 0), (0x918724, 0),
                           (0x918680, 0), (0x918690, 0), (0x959FD0, 0)):
        rt.write_int(address, value)
    # Synthetic 16 x 16 staggered map in unused vehicle storage (zero units).
    # All tiles are level, arid land. The two base squares are occupied.
    tile = bytearray(44)
    tile[0], tile[2], tile[3], tile[4], tile[7] = 0x60, 15, 1, 0xFE, 0xFF
    tiles = tile * 128
    for x, y, owner in ((8, 8, 1), (2, 2, 2)):
        offset = (y * 8 + x // 2) * 44
        tiles[offset + 2] = tiles[offset + 7] = owner
        struct.pack_into("<I", tiles, offset + 8, 1)
    rt.write(0x9951B0, bytes(tiles))
    rt.write(BASE + BASE_STRIDE, struct.pack("<hhBBB", 2, 2, 2, 2, 1))
    for address, value in ((0x9B8AF8, 16), (0x9B8AFC, 16), (0x6AEF44, 8),
                           (0x9B9594, 0x9951B0), (0x959FD4, 2), (0x9BA444, 10),
                           (0x95A0A0, -1), (0x9BA424, 0), (0x95D1B0 + FACTION_STRIDE, 2)):
        rt.write_int(address, value)
    rt.write(0x9536C0, struct.pack("<3i", 2, 1, 1))
    rt.growth_events = []

    def checkpoint(_emu, address, _size, _user):
        rt.growth_events.append(dict(event=GROWTH_EVENTS[address], population=population(rt),
                                     storage=rt.read_int(BASE + STORAGE)))

    def threshold(emu, _address, _size, _user):
        rt.growth_threshold = emu.reg_read(rt._regs.UC_X86_REG_EBP)

    rt._emu.hook_add(rt._uc.UC_HOOK_CODE, threshold, begin=0x504632, end=0x504632)
    for address in GROWTH_EVENTS:
        rt._emu.hook_add(rt._uc.UC_HOOK_CODE, checkpoint, begin=address, end=address)
    # popb, draw_tile and parse_say publish UI. Only popb's label is observed.
    # None of their return values feed the decisions under test.
    rt.popup_requests = []

    def popup(_this, args):
        label = rt.read(args[0], 64).split(bytes(1), 1)[0].decode("ascii")
        rt.popup_requests.append(label)
        return 0

    rt.add_stub(0x49A290, popup, argument_count=5, callee_pops=False)
    for address, count in ((0x477790, 3), (0x633880, 4)):
        rt.add_stub(address, lambda _this, _args: 0, argument_count=count, callee_pops=False)


def set_host(rt, address, host):
    rt.write_int(address, HOSTS.index(host) - 1)


def population(rt):
    return int.from_bytes(rt.read(BASE + 6, 1), "little", signed=True)


def growth(rt, d):
    rt.growth_events.clear()
    rt.growth_threshold = None
    rt.write(BASE, struct.pack("<hh", 8, 8))
    rt.write_int(BASE + 0x78, 1)
    rt.write_int(BASE + STATE, int(d["golden_age"]) << 2)
    rt.write_int(BASE + 0x34, int(d["objective"]) << 15)
    facilities = [n for key, n in (("creche", 2), ("hab_complex", 24), ("hab_dome", 25)) if d[key]]
    set_facilities(rt, BASE, *facilities)
    set_host(rt, 0x95A07C, d["cloning_vats"])
    rt.write_int(0x95D40C + OWNER * FACTION_STRIDE, d["social_growth"])
    rt.write_int(BASE + STORAGE, d["nutrient_storage"])
    rt.write_int(BASE + 0xBC, d["nutrient_intake"])
    rt.cdecl(NUTRIENTS)
    out = dict(effective_growth=rt.read_int(GROWTH_RATE), consumption=rt.read_int(BASE + 0xEC),
               surplus=rt.read_int(BASE + 0xCC), storage_after_nutrients=rt.read_int(BASE + STORAGE),
               nutrient_cost_factor=rt.cdecl(COST_FACTOR, OWNER, 0, SLOT))
    pc = rt.segment(GROWTH, GROWTH_STOPS, instruction_limit=1_000_000)
    out.update(checkpoint="returned" if pc == RETURN_ADDRESS else "base_removal",
               threshold=rt.growth_threshold, events=list(rt.growth_events), population=population(rt),
               storage=rt.read_int(BASE + STORAGE), final_surplus=rt.read_int(BASE + 0xCC))
    return out


def happiness(rt, d):
    set_host(rt, 0x95A094, d["telepathic_matrix"])
    rt.write_int(BASE + STATE, (int(d["prior_age"]) << 2) | (int(d["prior_riot"]) << 1))
    rt.write_int(BASE + 0x114, d["talents"])
    rt.write_int(BASE + 0x118, d["drones"])
    rt.write(BASE + 8, bytes([d["staple_turns"]]))
    pc = rt.segment(DRONES, HAPPINESS_STOPS)
    flags = rt.read_int(BASE + STATE)
    return dict(golden_age=bool(flags & 4), drone_riot=bool(flags & 2),
                riot_handler_entered=pc == HAPPINESS_STOPS[0])


def stockpile(rt, d):
    for offset, value in ((0x50, -38 if d["queued"] else 0), (0x44, -38 if d["was_queued"] else 0),
                          (0xD0, d["mineral_surplus"]), (0xFC, d["prior_economy"])):
        rt.write_int(BASE + offset, value)
    rt.segment(STOCKPILE, (0x501555,))
    return dict(economy=rt.read_int(BASE + 0xFC))


def colony(rt, d):
    # The completed unit's prototype offset and owner's faction offset are
    # already in the caller's frame. Record the original plan check and debit.
    rt.write_int(FRAME - 256 + 0x24, 52)
    rt.write_int(FRAME - 256 + 0x34, OWNER * FACTION_STRIDE)
    rt.write(0x9B0212 + 52, bytes([8 if d["colony_plan"] else 0]))
    rt.write_int(BASE + 0x34, int(d["objective"]) << 15)
    rt.write_int(0x95D1B0 + OWNER * FACTION_STRIDE, d["difficulty"])
    rt.write_int(BASE + STORAGE, d["nutrient_storage"])
    pc = rt.segment(POD_COST, POD_STOPS, registers={"ESI": 0})
    return dict(population=population(rt), storage=rt.read_int(BASE + STORAGE),
                base_removal_requested=pc == POD_STOPS[0])


OPERATIONS = dict(growth=growth, happiness=happiness, stockpile=stockpile, colony=colony)


def observe(rt, d):
    set_base(rt, SLOT, OWNER, d.get("population", 1))
    rt.popup_requests.clear()
    out = OPERATIONS[d["operation"]](rt, d)
    if d["operation"] in ("growth", "happiness"):
        out["popup_requests"] = list(rt.popup_requests)
    return out
