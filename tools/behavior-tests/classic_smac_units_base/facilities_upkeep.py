"""Call Classic facility upkeep, first liquidation and complete availability queries."""
import struct

from classic_smac import combat as layout, core
from classic_smac.economy_energy import BASE, BASE_SIZE
from classic_smac.runtime import IMAGE_BASE
from classic_smac_deep.ai_design import FUNCTIONS as DESIGN, REACTOR, HAS_TECH
from classic_smac_deep.ecology_garrison import FACILITIES
from economy.blocks import Blocks
from original import ProbeError, RETURN_ADDRESS, STACK_BASE
from units_facilities.checkpoints import run_until_first
from units_facilities.upkeep_original import ALGORITHM, PROJECT_IDS
from classic_smac.core import word

MAINTAIN = ("base_maint", 0x50B3E0, 0x50B637)
QUOTE = ("fac_maint", 0x50B350, 0x50B3DD)
MAINTENANCE = (MAINTAIN, QUOTE, FACILITIES[1], DESIGN[REACTOR], HAS_TECH, core.COST_FACTOR)
AVAIL = ("facility_avail", 0x5D1950, 0x5D1EAD)
AVAILABILITY = (AVAIL, ("has_project", 0x50C720, 0x50C751),
                ("is_coast", 0x4FA2E0, 0x4FA3A5), *FACILITIES)
FUNCTIONS = (*MAINTENANCE, *(fn for fn in AVAILABILITY if fn not in MAINTENANCE))
TABLE = 0x96E430
PROJECTS = 0x95A01C
SHARED_PROJECTS = {name: index - 70 for name, index in PROJECT_IDS.items() if index <= 100}
FIRST_REFUND, MAINTENANCE_RETURN = 0x50B605, 0x50B636


def observe_maintenance(oracle, data):
    owner = data["owner"]
    base = BASE + BASE_SIZE * data["base_id"]
    project_base = (data["base_id"] + 1) % 8
    faction = layout.FACTION_STRIDE * owner
    rules = layout.FACTION_RULE_STRIDE * owner
    flags = 0x95D1A8 + faction
    credits = 0x95D3C8 + faction
    total = 0x95D4A8 + faction
    bitmap = base + 140
    installed = bytearray(16)
    table = bytearray(34 * 48)
    for row in data["facilities"]:
        index = row["id"]
        installed[index // 8] |= 1 << (index % 8)
        struct.pack_into("<ii", table, 48 * index + 12, row["cost_rows"], row["upkeep"])
    for index in range(1, 34):
        struct.pack_into("<i", table, 48 * index + 20, 5)
    switch = 0x4F9FDC
    fixture = [
        (0x918720, word(base)), (0x6AAE18, word(data["base_id"])),
        (base + 4, bytes([owner])), (base + 80, word(data["current_item"])),
        (bitmap, bytes(installed)), (TABLE, bytes(table)),
        (core.TECH_TABLE + 5 * core.TECH_STRIDE + 36, struct.pack("<ii", -1, -1)),
        (core.TECH_OWNERS + 5, bytes([1 << owner if data["has_prerequisite"] else 0])),
        (flags, word(0x20 if data["carry"] else 0)), (credits, word(data["credits"])),
        (total, word(7)), (0x95D1B0 + faction, word(data["difficulty"])),
        (0x95A080, word(-1 if data["project"] == "absent" else project_base)),
        (BASE + BASE_SIZE * project_base + 4, bytes([owner if data["project"] == "ours" else owner % 7 + 1])),
        (0x95A9D4 + rules, word(len(data["bonuses"]))),
        (core.HUMAN_MASK, word(1 << owner)), (0x9B9528, word(99)),
        (0x9BA440, struct.pack("<ii", 10, 10)), (0x95D418 + faction, word(data["industry"])),
        (switch, oracle.image[switch - IMAGE_BASE:switch - IMAGE_BASE + 48]),
    ]
    for index in range(4):
        fixture.append((0x9B6C40 + index * 12,
                        struct.pack("<h", -1 if index < data["best_reactor"] else -2)))
    for index, bonus in enumerate(data["bonuses"]):
        fixture.extend(((0x95A9D8 + rules + 4 * index, word(2)),
                        (0x95A9F8 + rules + 4 * index, word(bonus["facility"]))))
    quotes = [
        oracle.execute(ALGORITHM, (row["id"], owner), fixture, function=QUOTE,
                       dependencies=(DESIGN[REACTOR][1:], HAS_TECH[1:]))
        for row in data["facilities"]
    ]
    fixture.append((STACK_BASE, bytes(4096)))
    machine = Blocks(oracle.image, [fn[1:] for fn in MAINTENANCE], fixture, (
        (STACK_BASE, STACK_BASE + 4096), (bitmap, bitmap + len(installed)),
        (flags, flags + 4), (credits, credits + 4), (total, total + 4),
    ))
    pc = run_until_first(machine, MAINTAIN[1], (MAINTENANCE_RETURN, FIRST_REFUND),
                         {"esp": STACK_BASE + 4096 - 16})
    bits = machine.read(bitmap, len(installed))
    return {
        "facility_quotes": quotes, "checkpoint": "refunded" if pc == FIRST_REFUND else "return",
        "credits": machine.i32(credits), "maintenance_total": machine.i32(total),
        "carry": bool(machine.i32(flags) & 0x20),
        "installed": [i for i in range(len(bits) * 8) if bits[i // 8] & (1 << (i % 8))],
    }


def observe_availability(oracle, data):
    owner = 2
    facility = data["facility"]
    bases = bytearray(3 * BASE_SIZE)
    struct.pack_into("<hhB", bases, 0, 4, 4, owner)
    bases[BASE_SIZE + 4], bases[2 * BASE_SIZE + 4] = owner, 5
    for item in data["installed"]:
        bases[140 + item // 8] |= 1 << (item % 8)
    for index, item in enumerate(data["queue"]):
        struct.pack_into("<i", bases, 80 + 4 * index, -item)
    tiles = bytearray(32 * 44)
    tiles[::44] = bytes([0x40 if data["site"] == "ocean" else 0x60]) * 32
    if data["site"] == "lake":
        tiles[(4 * 4 + 2) * 44] = 0x40
    if data["site"] == "coast":
        tiles[(4 * 4 + 3) * 44] = 0x40
    projects = [-1] * 33
    if data["project"] != "none":
        projects[SHARED_PROJECTS[data["project"]]] = 1 if data["host"] == "own" else 2
    prereq = data["prerequisite"]
    stack = bytearray(2048)
    sp_offset = len(stack) - 64
    struct.pack_into("<IIIII", stack, sp_offset, RETURN_ADDRESS, facility, owner, 0, data["queue_count"])
    sp = STACK_BASE + sp_offset
    fixture = [
        (BASE, bases), (PROJECTS, struct.pack("<33i", *projects)),
        (0x959FA4, word(0)), (0x959FCC, word(3)),
        (TABLE + 48 * facility + 20, word(-1 if prereq == "none" else 5)),
        (core.TECH_TABLE + 5 * core.TECH_STRIDE + 36,
         struct.pack("<ii", -2 if prereq == "disabled" else -1, -1)),
        (core.TECH_OWNERS + 5, bytes([1 << owner if prereq in ("known", "disabled") else 0])),
        (layout.FACTION_RULE_FLAGS + owner * layout.FACTION_RULE_STRIDE, word(0)),
        (layout.MAP_DIMENSIONS, struct.pack("<ii", 8, 8)), (layout.MAP_HALF_WIDTH, word(4)),
        (0x9B8B14, word(1)), (layout.MAP_POINTER, word(0x9F0000)),
        (0x9F0000, tiles), (STACK_BASE, stack),
    ]
    for address in (0x690D18, 0x69119C):
        offset = address - IMAGE_BASE
        fixture.append((address, oracle.image[offset:offset + 32]))
    mutable = ((STACK_BASE, sp), (sp + 4, sp + 20))
    machine = Blocks(oracle.image, [fn[1:] for fn in AVAILABILITY], fixture, mutable)
    # Both paths resume at the instruction just observed and return to the real caller frame.
    passed_tech, rejected = 0x5D1A1B, 0x5D1EA6
    pc = run_until_first(machine, AVAIL[1], (passed_tech, rejected), {"esp": sp})
    machine.run(pc, RETURN_ADDRESS)
    result = machine.reg("eax")
    if machine.reg("esp") != sp + 4 or result not in (0, 1):
        raise ProbeError("invalid Classic facility availability return")
    return {"checkpoint": "base_rules_return" if pc == passed_tech else "prerequisite_return",
            "available": bool(result)}


def observe(oracle, data):
    if data.get("query") == "availability":
        return observe_availability(oracle, data)
    return observe_maintenance(oracle, data)
