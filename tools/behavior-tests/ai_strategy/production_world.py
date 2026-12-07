"""One-base, unit-only world for the original base_build production chooser."""

import struct

from ai_mapgen.runner import boolean, fields, integer
from ai_strategy.world import BASE, FACTION_STRIDE, HEIGHT, TILES, WIDTH, place, put, tile, words
from protocol import ProtocolError

BUILD = "ai.production_unit_choice.v1"
ENTRY = 0x4F81A0
OUTPUT = 0x730000
FACTION = 2
TERRAINS = ("arid", "farm", "forest", "mine", "rocky")
# Shared Colony Pod, Former and Scout. The faction-specific slot is an attacker.
# Each tuple gives the unit slot, weapon slot, mineral cost in rows and plan.
DESIGNS = ((0, 17, 3, 8), (1, 18, 2, 9), (2, 0, 1, 2), (64 * FACTION, 1, 2, 0))


def validate(data):
    fields(data, ("population", "region_plan", "terrain", "garrison", "food_per_citizen",
                  "former_available"))
    integer(data["population"], 1, 8, "population")
    integer(data["region_plan"], 0, 8, "region plan")
    integer(data["food_per_citizen"], 1, 4, "food per citizen")
    if data["terrain"] not in TERRAINS:
        raise ProtocolError("unknown unit-choice terrain")
    boolean(data["garrison"], "garrison")
    boolean(data["former_available"], "former_available")


def rules(rt):
    put(rt, 0x9A64E8, (1 << FACTION) << 8)  # single active computer faction
    put(rt, 0x9A64D4, 20)
    put(rt, 0x949738, 3)  # road movement rate
    put(rt, 0x949750, 10, 10)
    put(rt, 0x94979C, 3, 3, 3, 2, 2, 2)
    put(rt, 0x949884, WIDTH * HEIGHT // 2, 14)
    put(rt, 0x96C9E8 + FACTION_STRIDE * FACTION, 3)
    put(rt, 0x96DA3C + FACTION_STRIDE * FACTION, 1)
    rt.write(0x96DB5C + FACTION_STRIDE * FACTION + 1, bytes([1]))
    for slot, yields in enumerate(((0, 2, 0), (3, 0, 0), (0, 0, 3))):
        put(rt, 0x946028 + slot * 28, -1, -2, *yields)
    for slot in range(3, 7):
        put(rt, 0x946028 + slot * 28, -2, -2, 0, 0, 0)
    facilities = bytearray(134 * 48)
    for slot in range(134):
        struct.pack_into("<iii", facilities, 48 * slot + 12, 4, 1, -2)
    rt.write(0x9A4B68, bytes(facilities))
    techs = bytearray(89 * 44)
    for slot in range(89):
        struct.pack_into("<ii", techs, 44 * slot + 36, -2, -2)
    rt.write(0x94F358, bytes(techs))
    for slot, weapon, cost, plan in DESIGNS:
        unit = bytearray(52)
        struct.pack_into("<BBBBxBb", unit, 36, 0, weapon, 0, 1, cost, plan)
        struct.pack_into("<Hh", unit, 48, 5, -1)
        rt.write(0x9AB868 + 52 * slot, bytes(unit))
    rt.write(0x94A330 + 72, bytes([1, 0, 0, 0, 1]))
    for slot, attack, mode in ((0, 1, 0), (1, 3, 0), (17, 0, 8), (18, 0, 9)):
        rt.write(0x94AE60 + 16 * slot + 8, bytes([attack, 0, mode, 1]))
    rt.write(0x94F278 + 8, bytes([1, 0, 1]))
    put(rt, 0x9A6488, 1)

    # The PE has no Windows loader. Reject calls through its import table.
    # No external service or random result is supplied for this contract.
    import unicorn
    from unicorn_runtime import ProbeError

    def reject_import(_emu, _access, address, _size, _value, _data):
        raise ProbeError(f"unit-choice call reached an unavailable Windows import at {address:#x}")

    rt._emu.hook_add(unicorn.UC_HOOK_MEM_READ, reject_import, begin=0x669000, end=0x66939F)
    rt.snapshot()


def observe(rt, data):
    rt.restore()
    faction_offset = FACTION * FACTION_STRIDE
    population = data["population"]
    present = int(data["garrison"])
    rt.write(0x96E35C + faction_offset + 1, bytes([data["region_plan"]]))
    put(rt, 0x96DA48 + faction_offset, population)
    put(rt, 0x96DA38 + faction_offset, present)
    rt.write(0x96D238 + faction_offset + 2, bytes([present]))
    rt.write(0x96DB5C + faction_offset - 256 + 2, struct.pack("<H", present))
    put(rt, 0x94973C, data["food_per_citizen"])
    rt.write(BASE, struct.pack("<hhBBB", 12, 8, FACTION, FACTION, population))
    put(rt, BASE + 68, 2)
    put(rt, BASE + 80, 2)
    put(rt, BASE + 120, 1, 0, 0, 0, 0)
    tiles = tile(data["terrain"]) * (WIDTH * HEIGHT // 2)
    place(tiles, 12, 8, "moist", occupant=FACTION, owner=FACTION, extra=1 | (2 * present))
    rt.write(TILES, bytes(tiles))
    put(rt, 0x9A64C8, present)
    if present:
        vehicle = bytearray(52)
        struct.pack_into("<hh", vehicle, 0, 12, 8)
        struct.pack_into("<h", vehicle, 10, 2)
        vehicle[14] = FACTION
        struct.pack_into("<hhh", vehicle, 46, 0, -1, -1)
        rt.write(0x952828, bytes(vehicle))
    if not data["former_available"]:
        rt.write(0x9AB868 + 52 + 48, struct.pack("<Hh", 0, -2))
    selected = rt.cdecl(ENTRY, 0, OUTPUT, OUTPUT + 4, OUTPUT + 8, instruction_limit=2_000_000)
    second, third, score = words(rt, OUTPUT, 3)
    return dict(selected_item=selected, second_item=second, third_item=third, score=score,
                queue_head=words(rt, BASE + 80, 1)[0], worked_mask=words(rt, BASE + 120, 1)[0],
                intake=list(words(rt, BASE + 176, 3)), surplus=list(words(rt, BASE + 208, 3)),
                talents=words(rt, BASE + 280, 1)[0], drones=words(rt, BASE + 284, 1)[0])
