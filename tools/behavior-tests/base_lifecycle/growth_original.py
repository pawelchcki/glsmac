"""Observe bounded nutrient, population, happiness, stockpile and pod transitions."""

import struct

from original import _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import RETURN_ADDRESS

from .runtime import BASE, BASE_STRIDE, FACTION_STRIDE, FRAME, run, set_base, set_facilities


ALGORITHM = "base_lifecycle.growth_and_upkeep.v1"
OWNER = 1
SLOT = 0
PROJECTS = 0x9A6514
HOSTS = ("unbuilt", "own", "rival")
STATE = 0x30
STORAGE = 0x3C
GROWTH_RATE = 0x90E918
NUTRIENTS = 0x4E9B70
COST_FACTOR = 0x4E4430
GROWTH = 0x4EF1C0
DRONES = 0x4F5CE0
STOCKPILE = 0x4EC32F
POD_COST = 0x4F13EA

# A population of zero transfers control to base_kill. The remaining cases
# run to the original return, including post-growth yield recalculation.
GROWTH_STOPS = (RETURN_ADDRESS, 0x4EF319)
GROWTH_EVENTS = {
    0x4EF4A5: "boom_recalculation", 0x4EF695: "growth_recalculation",
    0x4EF60A: "hab_limit_notice", 0x4EF715: "shortage_tile_search",
    0x4EF2FF: "starvation_loss", 0x4EF503: "growth_rate_floor",
}
HAPPINESS_STOPS = (0x4F4FDC, 0x4F5F24)
POD_STOPS = (0x4F1466, 0x4F151B)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown growth contract")
    d = case["input"]
    operation = d.get("operation")
    limits = {"population": (1, 126), "nutrient_storage": (-3, 2048)}
    switches, hosts = (), ()
    if operation == "growth":
        limits.update(social_growth=(-5, 7), nutrient_intake=(0, 512))
        switches = ("creche", "golden_age", "hab_complex", "hab_dome", "objective")
        hosts = ("cloning_vats",)
    elif operation == "happiness":
        limits = {"population": (1, 127), "talents": (0, 127), "drones": (0, 127),
                  "staple_turns": (0, 8)}
        switches = ("prior_age", "prior_riot")
        hosts = ("telepathic_matrix",)
    elif operation == "stockpile":
        limits = {"mineral_surplus": (-12, 1024), "prior_economy": (0, 1024)}
        switches = ("queued", "was_queued")
        hosts = ("energy_grid",)
    elif operation == "colony":
        limits.update(difficulty=(0, 5))
        switches = ("objective", "colony_plan")
    else:
        raise ProtocolError("unknown upkeep operation")
    _fields(d, {"operation", *limits, *switches, *hosts})
    for key, (low, high) in limits.items():
        _integer(d[key], low, high, key)
    if any(type(d[key]) is not bool for key in switches):
        raise ProtocolError("expected boolean lifecycle flag")
    if any(d[key] not in HOSTS for key in hosts):
        raise ProtocolError("unknown Secret Project host")
    if operation == "happiness" and d["talents"] + d["drones"] > d["population"]:
        raise ProtocolError("citizen totals exceed population")


def initialize(rt):
    rt.write(PROJECTS, b"\xff" * 256)
    rt.write(0x9A64E8, bytes((1 << OWNER, (1 << OWNER) | (1 << 2))))
    for faction in (1, 2):
        rt.write_int(0x96DA3C + FACTION_STRIDE * faction, 1)
    rt.write(BASE + BASE_STRIDE + 4, bytes([2]))  # project host for rival
    # Standard map cost level, human owner, standard nutrient and hab rules.
    for address, value in ((0x94A2A0, 2), (0x9A6488, 1), (0x949750, 10),
                           (0x94973C, 2), (0x94976C, 7), (0x949770, 14),
                           (0x9A649C, 0), (0x9A64C0, 0), (0x90EA34, 0),
                           (0x90E93C, 0), (0x90E904, 0), (0x9A64C8, 0)):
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
    rt.write(0x952828, bytes(tiles))
    rt.write(BASE + BASE_STRIDE, struct.pack("<hhBBB", 2, 2, 2, 2, 1))
    for address, value in ((0x949870, 16), (0x949874, 16), (0x68FAF0, 8),
                           (0x94A30C, 0x952828), (0x9A64CC, 2), (0x949754, 10),
                           (0x9A6614, -1), (0x949734, 0), (0x96C9E8 + FACTION_STRIDE, 2)):
        rt.write_int(address, value)
    rt.write(0x945F60, struct.pack("<3i", 2, 1, 1))
    rt.growth_events = []

    def checkpoint(_emu, address, _size, _user):
        rt.growth_events.append(dict(event=GROWTH_EVENTS[address], population=population(rt),
                                     storage=rt.read_int(BASE + STORAGE)))

    def threshold(emu, _address, _size, _user):
        rt.growth_threshold = emu.reg_read(rt._regs.UC_X86_REG_EBX)

    rt._emu.hook_add(rt._uc.UC_HOOK_CODE, threshold, begin=0x4EF382, end=0x4EF382)
    for address in GROWTH_EVENTS:
        rt._emu.hook_add(rt._uc.UC_HOOK_CODE, checkpoint, begin=address, end=address)
    # popb, draw_tile and parse_say publish UI. Only popb's label is observed.
    # None of their return values feed the decisions under test.
    rt.popup_requests = []

    def popup(_this, args):
        label = rt.read(args[0], 64).split(bytes(1), 1)[0].decode("ascii")
        rt.popup_requests.append(label)
        return 0

    rt.add_stub(0x48C650, popup, argument_count=5, callee_pops=False)
    for address, count in ((0x46AF40, 3), (0x625E50, 4)):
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
    set_host(rt, 0x9A6574, d["cloning_vats"])
    rt.write_int(0x96CC44 + OWNER * FACTION_STRIDE, d["social_growth"])
    rt.write_int(BASE + STORAGE, d["nutrient_storage"])
    rt.write_int(BASE + 0xC0, d["nutrient_intake"])
    rt.cdecl(NUTRIENTS)
    out = dict(effective_growth=rt.read_int(GROWTH_RATE), consumption=rt.read_int(BASE + 0xF0),
               surplus=rt.read_int(BASE + 0xD0), storage_after_nutrients=rt.read_int(BASE + STORAGE),
               nutrient_cost_factor=rt.cdecl(COST_FACTOR, OWNER, 0, SLOT))
    pc = rt.segment(GROWTH, GROWTH_STOPS, instruction_limit=1_000_000)
    out.update(checkpoint="returned" if pc == RETURN_ADDRESS else "base_removal",
               threshold=rt.growth_threshold, events=list(rt.growth_events), population=population(rt),
               storage=rt.read_int(BASE + STORAGE), final_surplus=rt.read_int(BASE + 0xD0))
    return out


def happiness(rt, d):
    set_host(rt, 0x9A658C, d["telepathic_matrix"])
    rt.write_int(BASE + STATE, (int(d["prior_age"]) << 2) | (int(d["prior_riot"]) << 1))
    rt.write_int(BASE + 0x118, d["talents"])
    rt.write_int(BASE + 0x11C, d["drones"])
    rt.write(BASE + 8, bytes([d["staple_turns"]]))
    pc = rt.segment(DRONES, HAPPINESS_STOPS)
    flags = rt.read_int(BASE + STATE)
    return dict(golden_age=bool(flags & 4), drone_riot=bool(flags & 2),
                riot_handler_entered=pc == HAPPINESS_STOPS[0])


def stockpile(rt, d):
    set_host(rt, 0x9A65A4, d["energy_grid"])
    for offset, value in ((0x50, -69 if d["queued"] else 0), (0x44, -69 if d["was_queued"] else 0),
                          (0xD4, d["mineral_surplus"]), (0x100, d["prior_economy"])):
        rt.write_int(BASE + offset, value)
    rt.segment(STOCKPILE, (0x4EC39A,))
    return dict(economy=rt.read_int(BASE + 0x100))


def colony(rt, d):
    # The completed unit's prototype offset and owner's faction offset are
    # already in the caller's frame. Record the original plan check and debit.
    rt.write_int(FRAME - 0x14, 52)
    rt.write_int(FRAME - 0x28, OWNER * FACTION_STRIDE)
    rt.write(0x9AB892 + 52, bytes([8 if d["colony_plan"] else 0]))
    rt.write_int(BASE + 0x34, int(d["objective"]) << 15)
    rt.write_int(0x96C9E8 + OWNER * FACTION_STRIDE, d["difficulty"])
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


if __name__ == "__main__":
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize))
