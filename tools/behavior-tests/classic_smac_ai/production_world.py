"""One-base, unit-only world for the original base_build production chooser."""

import struct

from classic_smac_ai.world import BASE, FACTION_STRIDE, HEIGHT, TILES, WIDTH, baseline, place, put, tile, words
from classic_smac.core import TECH_TABLE
from classic_smac_deep.ecology_garrison import PROTOTYPES, VEHICLES

ENTRY = 0x50CE20
OUTPUT = 0x730000
FACTION = 2
# Unit slot, Classic weapon component, mineral rows and plan.
DESIGNS = ((0, 14, 3, 8), (1, 15, 2, 9), (2, 0, 1, 2), (64 * FACTION, 1, 2, 0))


def rules(rt):
    baseline(rt)
    put(rt, 0x959FF0, (1 << FACTION) << 8)  # single active computer faction
    put(rt, 0x959FDC, 20)
    put(rt, 0x9BA428, 3)  # road movement rate
    put(rt, 0x9BA440, 10, 10)
    put(rt, 0x9BA48C, 3, 3, 3, 2, 2, 2)
    put(rt, 0x9B8B0C, WIDTH * HEIGHT // 2, 14)
    put(rt, 0x95D1B0 + FACTION_STRIDE * FACTION, 3)
    put(rt, 0x95E200 + FACTION_STRIDE * FACTION, 1)
    rt.write(0x95E320 + FACTION_STRIDE * FACTION + 1, bytes([1]))
    for slot, yields in enumerate(((0, 2, 0), (3, 0, 0), (0, 0, 3))):
        put(rt, 0x96E2B0 + slot * 28, -1, -2, *yields)
    for slot in range(3, 7):
        put(rt, 0x96E2B0 + slot * 28, -2, -2, 0, 0, 0)
    facilities = bytearray(72 * 48)
    for slot in range(72):
        struct.pack_into("<iii", facilities, 48 * slot + 12, 4, 1, -2)
    rt.write(0x96E430, bytes(facilities))
    techs = bytearray(89 * 44)
    for slot in range(89):
        struct.pack_into("<ii", techs, 44 * slot + 36, -2, -2)
    rt.write(TECH_TABLE, bytes(techs))
    for slot, weapon, cost, plan in DESIGNS:
        unit = bytearray(52)
        struct.pack_into("<BBBBxBb", unit, 36, 0, weapon, 0, 1, cost, plan)
        struct.pack_into("<Hh", unit, 48, 5, -1)
        rt.write(PROTOTYPES + 52 * slot, bytes(unit))
    rt.write(0x9B70F8 + 72, bytes([1, 0, 0, 0, 1]))
    for slot, attack, mode in ((0, 1, 0), (1, 3, 0), (14, 0, 8), (15, 0, 9)):
        rt.write(0x9B6FA8 + 16 * slot + 8, bytes([attack, 0, mode, 1]))
    rt.write(0x9B6F08 + 8, bytes([1, 0, 1]))

    # The PE has no Windows loader. Reject calls through its import table.
    # No external service or random result is supplied for this contract.
    import unicorn
    from unicorn_runtime import ProbeError

    def reject_import(_emu, _access, address, _size, _value, _data):
        raise ProbeError(f"unit-choice call reached an unavailable Windows import at {address:#x}")

    rt._emu.hook_add(unicorn.UC_HOOK_MEM_READ, reject_import, begin=0x68B000, end=0x68B3DB)


def observe(rt, data):
    faction_offset = FACTION * FACTION_STRIDE
    population = data["population"]
    present = int(data["garrison"])
    rt.write(0x95EB20 + faction_offset + 1, bytes([data["region_plan"]]))
    put(rt, 0x95E20C + faction_offset, population)
    put(rt, 0x95E1FC + faction_offset, present)
    rt.write(0x95D9FC + faction_offset + 2, bytes([present]))
    rt.write(0x95E320 + faction_offset - 256 + 2, struct.pack("<H", present))
    put(rt, 0x9BA42C, data["food_per_citizen"])
    rt.write(BASE, struct.pack("<hhBBB", 12, 8, FACTION, FACTION, population))
    put(rt, BASE + 68, 2)
    put(rt, BASE + 80, 2)
    put(rt, BASE + 120, 1, 0, 0, 0, 0)
    tiles = tile(data["terrain"]) * (WIDTH * HEIGHT // 2)
    place(tiles, 12, 8, "moist", occupant=FACTION, owner=FACTION, extra=1 | (2 * present))
    rt.write(TILES, bytes(tiles))
    put(rt, 0x959FD0, present)
    if present:
        vehicle = bytearray(52)
        struct.pack_into("<hh", vehicle, 0, 12, 8)
        struct.pack_into("<h", vehicle, 10, 2)
        vehicle[14] = FACTION
        struct.pack_into("<hhh", vehicle, 46, 0, -1, -1)
        rt.write(VEHICLES, bytes(vehicle))
    if not data["former_available"]:
        rt.write(PROTOTYPES + 52 + 48, struct.pack("<Hh", 0, -2))
    selected = rt.cdecl(ENTRY, 0, OUTPUT, OUTPUT + 4, OUTPUT + 8, instruction_limit=2_000_000)
    second, third, score = words(rt, OUTPUT, 3)
    return dict(selected_item=selected, second_item=second, third_item=third, score=score,
                queue_head=words(rt, BASE + 80, 1)[0], worked_mask=words(rt, BASE + 120, 1)[0],
                intake=list(words(rt, BASE + 172, 3)), surplus=list(words(rt, BASE + 204, 3)),
                talents=words(rt, BASE + 276, 1)[0], drones=words(rt, BASE + 280, 1)[0])
