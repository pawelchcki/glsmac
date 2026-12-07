"""Observe original facility maintenance, liquidation and bounded availability decisions."""

import struct

from combat.trace_runner import run_adapter
from combat_original import FACTION_RULE_STRIDE
from economy.blocks import Blocks
from original import FACTION_STRIDE, IMAGE_BASE, ProbeError, RETURN_ADDRESS, STACK_BASE, _integer
from protocol import ProtocolError, _fields
from units_facilities.checkpoints import run_until_first


ALGORITHM = "base.facility_upkeep.v1"
MAINTENANCE_FUNCTIONS = (
    ("base_maint", 0x004F65F0, 0x004F67E3),
    ("fac_maint", 0x004F6510, 0x004F65E7),
    ("facility bitfield", 0x0050BA00, 0x0050BA27),
    ("best_reactor", 0x0057EFA0, 0x0057EFE2),
    ("has_tech", 0x005B9F20, 0x005B9F89),
    ("cost_factor", 0x004E4430, 0x004E46C2),
)
NAME_CHECK = 0x005BA200
BASE_RULES = 0x005BA241
EARLY_RETURN = 0x005BA909
AVAILABILITY_FUNCTIONS = (
    ("facility_avail technology and ordinary-facility setup", 0x005BA0E0, NAME_CHECK + 1),
    ("facility_avail base checks", BASE_RULES, EARLY_RETURN + 1),
    ("has_project", 0x004F80D0, 0x004F8103),
    ("is_coast", 0x004E49D0, 0x004E4A91),
    ("has_fac", 0x00421670, 0x004216E9),
)
FUNCTIONS = (*MAINTENANCE_FUNCTIONS, *AVAILABILITY_FUNCTIONS)
PROJECT_IDS = {
    "human_genome": 70, "command_nexus": 71, "citizens_defense_force": 75, "virtual_world": 76,
    "planetary_transit_system": 77, "maritime_control_center": 80, "cyborg_factory": 87,
    "space_elevator": 97, "singularity_inductor": 98, "telepathic_matrix": 100,
    "cloudbase_academy": 105, "planetary_energy_grid": 106,
}
RETURN = 0x004F67E2
REFUNDED = 0x004F6797
BASE = 0x0097D040
FACILITIES = 0x009A4B68
SELF_AWARE_SITE = 0x009A6578
BONUSES = {"starting_facility": 2, "free_facility": 12}


def word(value):
    return struct.pack("<i", value)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unknown facility upkeep contract")
    v = case["input"]
    if isinstance(v, dict) and "query" in v:
        return validate_availability(v)
    _fields(v, {"owner", "base_id", "facilities", "bonuses", "has_prerequisite", "best_reactor",
                "difficulty", "credits", "current_item", "project", "carry", "industry"})
    for key, low, high in (("owner", 1, 7), ("base_id", 0, 7), ("best_reactor", 1, 4),
                           ("difficulty", 0, 5), ("credits", 0, 1000), ("current_item", -41, 63),
                           ("industry", -3, 5)):
        _integer(v[key], low, high, key)
    if type(v["has_prerequisite"]) is not bool or type(v["carry"]) is not bool:
        raise ProtocolError("prerequisite and carry flags must be boolean")
    if v["project"] not in ("absent", "ours", "foreign"):
        raise ProtocolError("unknown Self-Aware Colony location")
    facilities = v["facilities"]
    if not isinstance(facilities, list) or len(facilities) > 8:
        raise ProtocolError("expected at most eight installed facilities")
    previous = 0
    for row in facilities:
        _fields(row, {"id", "upkeep", "cost_rows"})
        _integer(row["id"], previous + 1, 41, "ascending facility id")
        _integer(row["upkeep"], 0, 16, "table upkeep")
        _integer(row["cost_rows"], 1, 64, "facility cost rows")
        previous = row["id"]
    bonuses = v["bonuses"]
    if not isinstance(bonuses, list) or len(bonuses) > 8:
        raise ProtocolError("expected at most eight faction bonuses")
    for row in bonuses:
        _fields(row, {"kind", "facility"})
        if not isinstance(row["kind"], str) or row["kind"] not in BONUSES:
            raise ProtocolError("unknown faction bonus")
        _integer(row["facility"], 1, 41, "bonus facility")
    return v


def observe(oracle, v):
    if v.get("query") == "availability":
        return observe_availability(oracle, v)
    owner = v["owner"]
    base = BASE + 308 * v["base_id"]
    project_base_id = (v["base_id"] + 1) % 8
    faction = FACTION_STRIDE * owner
    rules = FACTION_RULE_STRIDE * owner
    flags = 0x0096C9E0 + faction
    credits = 0x0096CC00 + faction
    total = 0x0096CCE0 + faction
    bitmap = base + 140
    installed = bytearray(16)
    table = bytearray(42 * 48)
    for row in v["facilities"]:
        index = row["id"]
        installed[index // 8] |= 1 << (index % 8)
        struct.pack_into("<ii", table, 48 * index + 12, row["cost_rows"], row["upkeep"])
    for index in range(1, 42):
        struct.pack_into("<i", table, 48 * index + 20, 5)  # synthetic prerequisite
    switch = 0x004E46C4
    fixture = [
        (0x0090EA30, word(base)), (0x00689370, word(v["base_id"])),
        (base + 4, bytes([owner])), (base + 80, word(v["current_item"])),
        (bitmap, bytes(installed)), (FACILITIES, bytes(table)),
        (flags, word(0x20 if v["carry"] else 0)), (credits, word(v["credits"])),
        (total, word(7)), (0x0096C9E8 + faction, word(v["difficulty"])),
        (SELF_AWARE_SITE, word(-1 if v["project"] == "absent" else project_base_id)),
        (BASE + 308 * project_base_id + 4, bytes([owner if v["project"] == "ours" else owner % 7 + 1])),
        (0x00946F5C + rules, word(len(v["bonuses"]))),
        (0x009A64E8, word(1 << owner)), (0x0094A2A0, word(99)),
        (0x00949750, struct.pack("<ii", 10, 10)), (0x0096CC50 + faction, word(v["industry"])),
        (switch, oracle.image[switch - IMAGE_BASE:switch - IMAGE_BASE + 48]),
        (0x0094F37C + 5 * 44, struct.pack("<ii", -1, -1)),
        (0x009A6670 + 5, bytes([1 << owner if v["has_prerequisite"] else 0])),
    ]
    for index in range(4):
        fixture.append((0x00952800 + index * 12,
                        struct.pack("<h", -1 if index < v["best_reactor"] else -2)))
    for index, bonus in enumerate(v["bonuses"]):
        fixture.extend(((0x00946F60 + rules + 4 * index, word(BONUSES[bonus["kind"]])),
                        (0x00946F80 + rules + 4 * index, word(bonus["facility"]))))
    quotes = [
        oracle.execute(ALGORITHM, (row["id"], owner), fixture, function=FUNCTIONS[1],
                       dependencies=[func[1:] for func in FUNCTIONS[3:5]],
                       timeout_microseconds=1_000_000)
        for row in v["facilities"]
    ]
    stack_size = 4096
    fixture.append((STACK_BASE, bytes(stack_size)))
    machine = Blocks(oracle.image, [f[1:] for f in MAINTENANCE_FUNCTIONS], fixture, (
        (STACK_BASE, STACK_BASE + stack_size), (bitmap, bitmap + len(installed)),
        (flags, flags + 4), (credits, credits + 4), (total, total + 4),
    ))
    pc = run_until_first(machine, FUNCTIONS[0][1], (RETURN, REFUNDED),
                         {"esp": STACK_BASE + stack_size - 16})
    bits = machine.read(bitmap, len(installed))
    return {
        "facility_quotes": quotes, "checkpoint": "refunded" if pc == REFUNDED else "return",
        "credits": machine.i32(credits), "maintenance_total": machine.i32(total),
        "carry": bool(machine.i32(flags) & 0x20),
        "installed": [i for i in range(len(bits) * 8) if bits[i // 8] & (1 << (i % 8))],
    }


def validate_availability(v):
    _fields(v, {"query", "facility", "prerequisite", "site", "installed", "queue", "queue_count",
                "project", "host", "expansion", "alien"})
    if v["query"] != "availability":
        raise ProtocolError("unknown facility query")
    _integer(v["facility"], 1, 41, "facility")
    if v["prerequisite"] not in ("none", "known", "unowned", "disabled"):
        raise ProtocolError("unsupported technology prerequisite")
    if v["site"] not in ("inland", "coast", "ocean", "lake"):
        raise ProtocolError("unsupported base site")
    if v["project"] not in ("none", *PROJECT_IDS) or v["host"] not in ("absent", "own", "rival"):
        raise ProtocolError("unsupported project or project host")
    if (v["project"] == "none") != (v["host"] == "absent"):
        raise ProtocolError("project and host must be specified together")
    for field in ("expansion", "alien"):
        if type(v[field]) is not bool:
            raise ProtocolError(f"{field} must be a boolean")
    for field in ("installed", "queue"):
        ids = v[field]
        if not isinstance(ids, list) or len(ids) > 8:
            raise ProtocolError(f"{field} must contain at most eight facility IDs")
        for facility_id in ids:
            _integer(facility_id, 1, 41, "facility ID")
        if field == "installed" and ids != sorted(set(ids)):
            raise ProtocolError("installed IDs must be unique and ascending")
    _integer(v["queue_count"], 0, len(v["queue"]), "queue_count")
    return v


def observe_availability(oracle, v):
    owner = 2
    facility = v["facility"]
    bases = bytearray(3 * 308)
    struct.pack_into("<hhB", bases, 0, 4, 4, owner)
    bases[308 + 4], bases[616 + 4] = owner, 5
    for item in v["installed"]:
        bases[140 + item // 8] |= 1 << (item % 8)
    for index, item in enumerate(v["queue"]):
        struct.pack_into("<i", bases, 80 + 4 * index, -item)

    tiles = bytearray(32 * 44)
    for tile in range(32):
        tiles[tile * 44] = 0x40 if v["site"] == "ocean" else 0x60
    # In a lake the center is water and every neighboring square is land.
    if v["site"] == "lake":
        tiles[(4 * 4 + 2) * 44] = 0x40
    if v["site"] == "coast":
        tiles[(4 * 4 + 3) * 44] = 0x40  # adjacent (6,4)
    projects = [-1] * 37
    if v["project"] != "none":
        projects[PROJECT_IDS[v["project"]] - 70] = 1 if v["host"] == "own" else 2
    prereq = v["prerequisite"]
    stack = bytearray(2048)
    sp_offset = len(stack) - 64
    struct.pack_into("<IIIII", stack, sp_offset, RETURN_ADDRESS, facility, owner, 0, v["queue_count"])
    sp = STACK_BASE + sp_offset
    scratch = 0x009B86A0
    fixture = [
        (BASE, bases), (0x009A6514, struct.pack("<37i", *projects)),
        (0x009A649C, word(0)), (0x009A64C4, word(3)), (0x009A6488, word(int(v["expansion"]))),
        (FACILITIES + 48 * facility + 20, word(-1 if prereq == "none" else 5)),
        (0x0094F37C + 5 * 44, struct.pack("<ii", -2 if prereq == "disabled" else -1, -1)),
        (0x009A6675, bytes([1 << owner if prereq in ("known", "disabled") else 0])),
        (0x00946F58 + owner * FACTION_RULE_STRIDE, word(0x80 if v["alien"] else 0)),
        (0x00949870, struct.pack("<ii", 8, 8)), (0x0068FAF0, word(4)), (0x0094988C, word(1)),
        (0x0094A30C, word(0x009F0000)), (0x009F0000, tiles), (scratch, bytes(1)), (STACK_BASE, stack),
    ]
    # The coastal helper reads its own eight fixed neighbor coordinate pairs.
    for address in (0x0066EFC0, 0x0066F444):
        offset = address - IMAGE_BASE
        fixture.append((address, oracle.image[offset:offset + 32]))
    mutable = ((STACK_BASE, sp), (sp + 4, sp + 20), (scratch, scratch + 1))
    code = [f[1:] for f in AVAILABILITY_FUNCTIONS] + [MAINTENANCE_FUNCTIONS[2][1:]]
    machine = Blocks(oracle.image, code, fixture, mutable)
    pc = run_until_first(machine, AVAILABILITY_FUNCTIONS[0][1], (EARLY_RETURN, NAME_CHECK), {"esp": sp})
    if pc == NAME_CHECK:
        # Keep the original frame, registers and globals. The skipped faction
        # name check only has item-specific exits for project IDs 101 and 102.
        machine.run(BASE_RULES, RETURN_ADDRESS)
    else:
        machine.run(EARLY_RETURN, RETURN_ADDRESS)
    result = machine.reg("eax")
    if machine.reg("esp") != sp + 4 or result not in (0, 1):
        raise ProbeError("invalid facility decision return")
    return {"checkpoint": "base_rules_return" if pc == NAME_CHECK else "prerequisite_return",
            "available": bool(result)}


if __name__ == "__main__":
    raise SystemExit(run_adapter(__file__, ALGORITHM, FUNCTIONS, validate_case, observe))
