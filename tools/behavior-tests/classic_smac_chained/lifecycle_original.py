"""Observe the full worked-land through capture cascade in one Classic PE image."""

import struct

from ai_strategy import world as terrain
from base_lifecycle import capture_original as capture_services
from base_lifecycle import specialists_original as specialists
from base_lifecycle.runtime import FACILITIES, FRAME
from chained_scenarios import base_lifecycle_original as paired
from classic_smac import economy_energy as energy
from classic_smac import tiles as layout
from classic_smac_ai import world
from classic_smac_deep import ecology_garrison as ecology
from classic_smac_units_base import lifecycle_capture as capture
from classic_smac_units_base import lifecycle_growth as growth
from classic_smac_units_base import orbital
from unicorn_runtime import ProbeError

from . import economy_original
from .runtime import run


ALGORITHM = paired.ALGORITHM
validate_case = paired.validate_case
BASE, BASE_STRIDE, FACTION_STRIDE = layout.BASE_TABLE, layout.BASE_STRIDE, layout.FACTION_STRIDE
OWNER, CAPTOR = 2, 1
OWNER_OFFSET = OWNER * FACTION_STRIDE
POSITION = (12, 8)
WORK_TILE = (14, 8)
RESOURCE_YIELD = 0x4FD380
FACTION_POPULATION = 0x95E20C
FACTION_ORBITALS = 0x95D9AC
STOCKPILE_ORDER = -38
INTAKE, FOOD_SURPLUS, MINERAL_SURPLUS = 0xBC, 0xCC, 0xD0
CONSUMPTION, INCOME = 0xEC, 0xFC
TALENTS, DRONES = 0x114, 0x118


def initialize(rt):
    growth.initialize(rt)
    capture.initialize(rt)
    world.baseline(rt)
    for i, row in enumerate(specialists.ROLES.values()):
        rt.write(orbital.CITIZENS + i * 28 + 8, struct.pack("<5i", *row))
    # No player has a specialist upgrade technology. Doctor is an available saved role.
    rt.write(0x95A0FC, bytes(89))
    rt.write_int(0x9B8B10, 56)
    rt.write(0x959FF0, bytes((1 << capture.VIEWER, (1 << OWNER) | (1 << CAPTOR) | (1 << capture.VIEWER))))
    rt.write_int(capture.BASE_COUNT, 3)
    rt.write_int(0x95D1B0 + OWNER_OFFSET, 4)
    for faction, count, pop, credits in ((OWNER, 2, 0, 997), (CAPTOR, 1, 8, 23)):
        delta = FACTION_STRIDE * faction
        rt.write_int(capture.BASES_OWNED + delta, count)
        rt.write_int(FACTION_POPULATION + delta, pop)
        rt.write_int(capture.CREDITS + delta, credits)
        rt.write(0x95E320 + delta + 1, bytes([count]))

    # Capture inside base_yield/base_energy without splitting their call frames.
    rt.samples = None

    def snapshot(_emu, address, _size, _user):
        if rt.samples is None:
            return
        if address == orbital.AFTER_ORBITALS:
            values = dict(orbital_intake=list(world.words(rt, BASE + INTAKE, 3)))
        elif address == orbital.AFTER_SPECIALISTS:
            values = dict(assigned_jobs=jobs(rt), income=list(world.words(rt, BASE + INCOME, 3)))
        else:
            values = dict(economy=rt.read_int(BASE + INCOME), mineral_surplus=rt.read_int(BASE + MINERAL_SURPLUS))
        rt.samples.append((address, values))

    for address in (orbital.AFTER_ORBITALS, orbital.AFTER_SPECIALISTS, growth.STOCKPILE, energy.BEFORE_MOOD):
        rt._emu.hook_add(rt._uc.UC_HOOK_CODE, snapshot, begin=address, end=address)


def fixture(rt, d):
    tiles = world.tile(d["background"]) * (world.WIDTH * world.HEIGHT // 2)
    world.place(tiles, *WORK_TILE, d["land"])
    for slot, xy, faction, pop in ((0, POSITION, OWNER, d["population"]), (1, (4, 4), OWNER, 4),
                                   (2, (20, 4), CAPTOR, 8)):
        addr = BASE + slot * BASE_STRIDE
        rt.write(addr, bytes(BASE_STRIDE))
        rt.write(addr, struct.pack("<hhBBB", *xy, faction, faction, pop))
        rt.write(addr + 10, bytes([1 << faction]))
        world.place(tiles, *xy, "moist", occupant=faction, owner=faction, extra=1)
    rt.write(world.TILES, bytes(tiles))
    economy_original.facilities(rt, BASE, 7, 8, *([29] if d["aerospace_complex"] else []))
    economy_original.facilities(rt, BASE + BASE_STRIDE, 1)
    economy_original.facilities(rt, BASE + 2 * BASE_STRIDE, 1)
    rt.write_int(FACTION_POPULATION + OWNER_OFFSET, d["population"] + 4)
    rt.write_int(BASE + growth.STORAGE, d["food_store"])
    rt.write_int(BASE + 0x50, STOCKPILE_ORDER if d["stockpile"] else 0)
    rt.write_int(BASE + 0x44, STOCKPILE_ORDER)
    rt.write_int(BASE + 0x78, 1)
    rt.write_int(BASE + 0x7C, d["saved_specialists"])
    rt.write_int(BASE + 0x84, sum(1 << (4 * i) for i in range(d["saved_specialists"])))
    rt.write_int(0x95D400 + OWNER_OFFSET, d["social_talent"])
    rt.write_int(0x95D4CC + OWNER_OFFSET, d["psych_tenths"])
    rt.write_int(0x95D4D0 + OWNER_OFFSET, 2)
    world.put(rt, FACTION_ORBITALS + OWNER_OFFSET, *([d["orbitals"]] * 3), 0)
    rt.write(capture.CRT_THREAD + 20, struct.pack("<I", d["seed"]))
    rt.growth_events.clear()
    rt.popup_requests.clear()
    rt.growth_threshold = None


def jobs(rt):
    count = rt.read_int(BASE + 0x7C)
    if not 0 <= count <= 16:
        raise ProbeError("unexpected specialist count")
    packed = int.from_bytes(rt.read(BASE + 0x84, 8), "little")
    return [(packed >> (4 * index)) & 15 for index in range(count)]


def citizens(rt):
    return dict(population=growth.population(rt), food_store=rt.read_int(BASE + growth.STORAGE),
                food_surplus=rt.read_int(BASE + FOOD_SURPLUS), talents=rt.read_int(BASE + TALENTS),
                drones=rt.read_int(BASE + DRONES))


def holdings(rt):
    installed = int.from_bytes(rt.read(BASE + FACILITIES, 8), "little")
    return dict(position=list(struct.unpack("<hh", rt.read(BASE, 4))),
                owner=rt.read(BASE + 4, 1)[0], population=growth.population(rt),
                facilities=[idx for idx in range(1, 34) if installed & (1 << idx)],
                defender_credits=rt.read_int(capture.CREDITS + OWNER_OFFSET),
                captor_credits=rt.read_int(capture.CREDITS + CAPTOR * FACTION_STRIDE))


def observe(rt, d):
    fixture(rt, d)
    checks = []

    def mark(step, **values):
        checks.append(dict(step=step, **values))

    for kind, resource in enumerate(("nutrients", "minerals", "energy")):
        amount = rt.cdecl(RESOURCE_YIELD, kind, OWNER, 0, *WORK_TILE)
        mark("tile_" + resource, units=amount)
    rt.samples = []
    rt.cdecl(orbital.YIELD, instruction_limit=1_000_000)
    if [pc for pc, _ in rt.samples] != [orbital.AFTER_ORBITALS]:
        raise ProbeError("missed orbital intake checkpoint")
    mark("satellites", **rt.samples[0][1])
    rt.samples = None
    mark("worked_land", worked_mask=rt.read_int(BASE + 0x78), jobs=jobs(rt),
         intake=list(world.words(rt, BASE + INTAKE, 3)), terraforming_weight=rt.read_int(BASE + 72))
    rt.cdecl(growth.NUTRIENTS)
    mark("nutrients", **citizens(rt), consumption=rt.read_int(BASE + CONSUMPTION))
    rt.cdecl(ecology.MINERALS[1])
    mark("minerals", surplus=rt.read_int(BASE + MINERAL_SURPLUS), eco_damage=rt.read_int(BASE + 72))
    rt.samples = []
    rt.cdecl(energy.ENTRY)
    expected = ((orbital.AFTER_SPECIALISTS, "specialists"),
                (growth.STOCKPILE, "stockpile_entry"), (energy.BEFORE_MOOD, "stockpile_exit"))
    if [pc for pc, _ in rt.samples] != [pc for pc, _ in expected]:
        raise ProbeError("base_energy missed an ordered checkpoint")
    for (_, name), (_, values) in zip(expected, rt.samples):
        mark(name, **values)
    rt.samples = None
    mark("psych", **citizens(rt), income=list(world.words(rt, BASE + INCOME, 3)))
    rt.cdecl(growth.GROWTH, instruction_limit=1_000_000)
    mark("growth", **citizens(rt), threshold=rt.growth_threshold, events=list(rt.growth_events),
         popups=list(rt.popup_requests))
    rt.popup_requests.clear()
    pc = rt.segment(growth.DRONES, growth.HAPPINESS_STOPS)
    flags = rt.read_int(BASE + growth.STATE)
    mark("happiness", **citizens(rt), golden_age=bool(flags & 4), drone_riot=bool(flags & 2),
         riot_handler=pc == growth.HAPPINESS_STOPS[0], popups=list(rt.popup_requests))
    quote = rt.cdecl(capture.STEAL_ENERGY, 0)
    mark("plunder_quote", credits=quote, **holdings(rt))
    # Only the cdecl arguments are staged between the quote and capture.
    rt.write(FRAME - 256 + 4, struct.pack("<3I", 0, CAPTOR, int(d["probe_capture"])))
    rt.segment(capture.CAPTURE_BASE, (capture.AFTER_TECH,), instruction_limit=2_000_000)
    mark("captured", **holdings(rt), defender_bases=rt.read_int(capture.BASES_OWNED + OWNER_OFFSET),
         captor_bases=rt.read_int(capture.BASES_OWNED + CAPTOR * FACTION_STRIDE))
    return dict(checkpoints=checks)


if __name__ == "__main__":
    sources = (terrain, world, capture_services, growth, capture, specialists, orbital, energy,
               ecology, layout, paired, economy_original)
    raise SystemExit(run(__file__, ALGORITHM, validate_case, observe, initialize,
                         extra_sources=[module.__file__ for module in sources]))
